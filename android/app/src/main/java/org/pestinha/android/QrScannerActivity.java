package org.pestinha.android;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.hardware.camera2.*;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.media.Image;
import android.media.ImageReader;
import android.os.*;
import android.util.Size;
import android.view.*;
import android.widget.*;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import java.nio.ByteBuffer;
import java.util.*;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public class QrScannerActivity extends Activity {
    public static final String EXTRA_QR_TEXT = "qr_text";
    private static final int REQ_CAMERA = 88;

    private TextureView textureView;
    private TextView hintView;
    private Button flashBtn;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private HandlerThread camThread;
    private Handler camHandler;
    private CameraDevice cameraDevice;
    private CameraCaptureSession captureSession;
    private CaptureRequest.Builder previewBuilder;
    private ImageReader imageReader;
    private Surface previewSurface;
    private MultiFormatReader qrReader;
    private Size previewSize = new Size(1280, 720);
    private Size analysisSize = new Size(640, 480);
    private int sensorOrientation = 90;
    private boolean hasFlash = false;
    private boolean flashOn = false;
    private volatile boolean found = false;
    private long lastDecodeAt = 0L;
    private byte[] yBuf;
    private final Semaphore cameraLock = new Semaphore(1);

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        Map<DecodeHintType, Object> hints = new EnumMap<>(DecodeHintType.class);
        hints.put(DecodeHintType.POSSIBLE_FORMATS, Collections.singletonList(BarcodeFormat.QR_CODE));
        hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
        qrReader = new MultiFormatReader();
        qrReader.setHints(hints);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);

        textureView = new TextureView(this);
        root.addView(textureView, new FrameLayout.LayoutParams(-1, -1));

        ScannerOverlay overlay = new ScannerOverlay(this);
        root.addView(overlay, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout topBar = new LinearLayout(this);
        topBar.setOrientation(LinearLayout.VERTICAL);
        topBar.setPadding(Design.dp(this, 20), Design.dp(this, 42), Design.dp(this, 20), Design.dp(this, 16));
        topBar.setGravity(Gravity.CENTER_HORIZONTAL);
        TextView title = new TextView(this);
        title.setText("ESCANEAR QR CODE DO PC");
        title.setTextColor(Design.ACCENT);
        title.setTextSize(15);
        title.setLetterSpacing(0.12f);
        title.setGravity(Gravity.CENTER);
        topBar.addView(title);

        hintView = new TextView(this);
        hintView.setText("Aponte a câmera para o QR Code na aba Teletransporte do Pestinha+ no PC");
        hintView.setTextColor(Color.WHITE);
        hintView.setTextSize(14);
        hintView.setGravity(Gravity.CENTER);
        hintView.setPadding(0, Design.dp(this, 8), 0, 0);
        topBar.addView(hintView);
        root.addView(topBar, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));

        LinearLayout bottomRow = new LinearLayout(this);
        bottomRow.setOrientation(LinearLayout.HORIZONTAL);
        bottomRow.setPadding(Design.dp(this, 20), Design.dp(this, 16), Design.dp(this, 20), Design.dp(this, 32));
        flashBtn = Design.iconButton(bottomRow, "flash", "Lanterna: OFF", "secondary", this::toggleFlash);
        Button cancelBtn = Design.iconButton(bottomRow, "close", "Cancelar", "secondary", () -> {
            setResult(RESULT_CANCELED);
            finish();
        });
        LinearLayout.LayoutParams lp1 = new LinearLayout.LayoutParams(0, -2, 1);
        lp1.rightMargin = Design.dp(this, 10);
        flashBtn.setLayoutParams(lp1);
        cancelBtn.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
        root.addView(bottomRow, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));

        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int topPad, botPad;
            if (Build.VERSION.SDK_INT >= 30) {
                Insets sb = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                topPad = sb.top;
                botPad = sb.bottom;
            } else {
                topPad = insets.getSystemWindowInsetTop();
                botPad = insets.getSystemWindowInsetBottom();
            }
            topBar.setPadding(Design.dp(this, 20), Design.dp(this, 24) + topPad, Design.dp(this, 20), Design.dp(this, 16));
            bottomRow.setPadding(Design.dp(this, 20), Design.dp(this, 16), Design.dp(this, 20), Design.dp(this, 24) + botPad);
            return insets;
        });

        setContentView(root);
        root.requestApplyInsets();
        textureView.setSurfaceTextureListener(surfaceListener);
    }

    private final TextureView.SurfaceTextureListener surfaceListener = new TextureView.SurfaceTextureListener() {
        @Override public void onSurfaceTextureAvailable(SurfaceTexture surface, int width, int height) {
            configureTransform(width, height);
            ensureCameraPermissionAndOpen();
        }
        @Override public void onSurfaceTextureSizeChanged(SurfaceTexture surface, int width, int height) {
            configureTransform(width, height);
        }
        @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture surface) { return true; }
        @Override public void onSurfaceTextureUpdated(SurfaceTexture surface) {}
    };

    private void configureTransform(int viewW, int viewH) {
        if (textureView == null || previewSize == null || viewW <= 0 || viewH <= 0) return;
        Matrix m = new Matrix();
        RectF viewRect = new RectF(0, 0, viewW, viewH);
        boolean swapped = (sensorOrientation == 90 || sensorOrientation == 270);
        float bufW = swapped ? previewSize.getHeight() : previewSize.getWidth();
        float bufH = swapped ? previewSize.getWidth() : previewSize.getHeight();
        float scale = Math.max(viewW / bufW, viewH / bufH);
        m.setScale((bufW * scale) / viewW, (bufH * scale) / viewH, viewRect.centerX(), viewRect.centerY());
        textureView.setTransform(m);
    }

    private void ensureCameraPermissionAndOpen() {
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_CAMERA);
            return;
        }
        openCamera();
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_CAMERA) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                if (textureView.isAvailable()) openCamera();
            } else {
                Toast.makeText(this, "Permissão de câmera necessária para ler o QR Code.", Toast.LENGTH_LONG).show();
                setResult(RESULT_CANCELED);
                finish();
            }
        }
    }

    private void startCameraThread() {
        if (camThread != null) return;
        camThread = new HandlerThread("QrCam");
        camThread.start();
        camHandler = new Handler(camThread.getLooper());
    }

    private void stopCameraThread() {
        if (camThread != null) {
            camThread.quitSafely();
            try { camThread.join(400); } catch (InterruptedException ignored) {}
            camThread = null;
            camHandler = null;
        }
    }

    private void openCamera() {
        if (cameraDevice != null || found) return;
        startCameraThread();
        CameraManager mgr = getSystemService(CameraManager.class);
        if (mgr == null) {
            hintView.setText("Câmera indisponível neste dispositivo.");
            return;
        }
        try {
            String chosenId = null;
            for (String id : mgr.getCameraIdList()) {
                CameraCharacteristics ch = mgr.getCameraCharacteristics(id);
                Integer facing = ch.get(CameraCharacteristics.LENS_FACING);
                if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) {
                    chosenId = id;
                    break;
                }
                if (chosenId == null) chosenId = id;
            }
            if (chosenId == null) {
                hintView.setText("Nenhuma câmera encontrada.");
                return;
            }
            CameraCharacteristics ch = mgr.getCameraCharacteristics(chosenId);
            Integer orient = ch.get(CameraCharacteristics.SENSOR_ORIENTATION);
            if (orient != null) sensorOrientation = orient;
            Boolean flashAvail = ch.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            hasFlash = Boolean.TRUE.equals(flashAvail);
            flashBtn.setEnabled(hasFlash);
            StreamConfigurationMap map = ch.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
            if (map != null) {
                previewSize = chooseBestSize(map.getOutputSizes(SurfaceTexture.class), 1280, 960);
                analysisSize = chooseBestSize(map.getOutputSizes(ImageFormat.YUV_420_888), 960, 720);
            }
            ui.post(() -> configureTransform(textureView.getWidth(), textureView.getHeight()));
            imageReader = ImageReader.newInstance(analysisSize.getWidth(), analysisSize.getHeight(), ImageFormat.YUV_420_888, 2);
            imageReader.setOnImageAvailableListener(this::onFrameAvailable, camHandler);
            if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return;
            if (!cameraLock.tryAcquire(1200, TimeUnit.MILLISECONDS)) {
                hintView.setText("Câmera ocupada, tente novamente.");
                return;
            }
            mgr.openCamera(chosenId, stateCallback, camHandler);
        } catch (Exception e) {
            cameraLock.release();
            hintView.setText("Erro ao abrir câmera: " + e.getMessage());
        }
    }

    private static Size chooseBestSize(Size[] sizes, int maxW, int maxH) {
        if (sizes == null || sizes.length == 0) return new Size(640, 480);
        Size best = sizes[0];
        int bestArea = 0;
        for (Size s : sizes) {
            if (s.getWidth() <= maxW && s.getHeight() <= maxH) {
                int area = s.getWidth() * s.getHeight();
                if (area > bestArea) {
                    best = s;
                    bestArea = area;
                }
            }
        }
        return best;
    }

    private final CameraDevice.StateCallback stateCallback = new CameraDevice.StateCallback() {
        @Override public void onOpened(CameraDevice camera) {
            cameraLock.release();
            cameraDevice = camera;
            startPreviewSession();
        }
        @Override public void onDisconnected(CameraDevice camera) {
            cameraLock.release();
            closeCamera();
        }
        @Override public void onError(CameraDevice camera, int error) {
            cameraLock.release();
            closeCamera();
            ui.post(() -> { if (!isFinishing()) hintView.setText("Erro na câmera (código " + error + ")."); });
        }
    };

    private void startPreviewSession() {
        if (cameraDevice == null || !textureView.isAvailable() || imageReader == null) return;
        try {
            SurfaceTexture st = textureView.getSurfaceTexture();
            st.setDefaultBufferSize(previewSize.getWidth(), previewSize.getHeight());
            if (previewSurface != null) {
                try { previewSurface.release(); } catch (Throwable ignored) {}
            }
            previewSurface = new Surface(st);
            Surface readerSurface = imageReader.getSurface();
            previewBuilder = cameraDevice.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            previewBuilder.addTarget(previewSurface);
            previewBuilder.addTarget(readerSurface);
            previewBuilder.set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            previewBuilder.set(CaptureRequest.CONTROL_AE_MODE, CaptureRequest.CONTROL_AE_MODE_ON);
            if (hasFlash && flashOn) {
                previewBuilder.set(CaptureRequest.FLASH_MODE, CaptureRequest.FLASH_MODE_TORCH);
            }
            cameraDevice.createCaptureSession(Arrays.asList(previewSurface, readerSurface), new CameraCaptureSession.StateCallback() {
                @Override public void onConfigured(CameraCaptureSession session) {
                    if (cameraDevice == null) return;
                    captureSession = session;
                    try {
                        captureSession.setRepeatingRequest(previewBuilder.build(), null, camHandler);
                    } catch (CameraAccessException ignored) {}
                }
                @Override public void onConfigureFailed(CameraCaptureSession session) {
                    ui.post(() -> { if (!isFinishing()) hintView.setText("Não foi possível iniciar a visualização da câmera."); });
                }
            }, camHandler);
        } catch (Exception e) {
            ui.post(() -> { if (!isFinishing()) hintView.setText("Falha na sessão de câmera: " + e.getMessage()); });
        }
    }

    private void toggleFlash() {
        if (!hasFlash || captureSession == null || previewBuilder == null) return;
        flashOn = !flashOn;
        flashBtn.setText(flashOn ? "Lanterna: ON" : "Lanterna: OFF");
        try {
            previewBuilder.set(CaptureRequest.FLASH_MODE, flashOn ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);
            captureSession.setRepeatingRequest(previewBuilder.build(), null, camHandler);
        } catch (CameraAccessException ignored) {}
    }

    private void onFrameAvailable(ImageReader reader) {
        Image img = null;
        try {
            img = reader.acquireLatestImage();
            if (img == null || found) return;
            long now = SystemClock.uptimeMillis();
            if (now - lastDecodeAt < 110L) return;
            lastDecodeAt = now;

            int w = img.getWidth();
            int h = img.getHeight();
            Image.Plane yPlane = img.getPlanes()[0];
            ByteBuffer buf = yPlane.getBuffer();
            int rowStride = yPlane.getRowStride();
            int pixelStride = yPlane.getPixelStride();
            int needed = w * h;
            if (yBuf == null || yBuf.length != needed) yBuf = new byte[needed];
            if (pixelStride == 1 && rowStride == w) {
                buf.get(yBuf, 0, needed);
            } else {
                byte[] rowTmp = new byte[rowStride];
                for (int r = 0; r < h; r++) {
                    int remaining = buf.remaining();
                    if (remaining <= 0) break;
                    int toRead = Math.min(rowStride, remaining);
                    buf.get(rowTmp, 0, toRead);
                    if (pixelStride == 1) {
                        System.arraycopy(rowTmp, 0, yBuf, r * w, Math.min(w, toRead));
                    } else {
                        for (int c = 0; c < w; c++) {
                            int idx = c * pixelStride;
                            yBuf[r * w + c] = idx < toRead ? rowTmp[idx] : 0;
                        }
                    }
                }
            }
            String decoded = tryDecode(yBuf, w, h);
            if (decoded != null) {
                final String resultText = decoded.trim();
                if (resultText.startsWith("pestinha://")) {
                    found = true;
                    ui.post(() -> {
                        SoundEngine.play(this, "achievement");
                        Intent out = new Intent();
                        out.putExtra(EXTRA_QR_TEXT, resultText);
                        setResult(RESULT_OK, out);
                        finish();
                    });
                } else {
                    ui.post(() -> { if (!isFinishing()) hintView.setText("QR Code reconhecido não é do Pestinha+. Aponte para o QR do PC."); });
                }
            }
        } catch (Throwable ignored) {
        } finally {
            if (img != null) img.close();
        }
    }

    private String tryDecode(byte[] yData, int w, int h) {
        try {
            PlanarYUVLuminanceSource src = new PlanarYUVLuminanceSource(yData, w, h, 0, 0, w, h, false);
            BinaryBitmap bmp = new BinaryBitmap(new HybridBinarizer(src));
            Result res = qrReader.decodeWithState(bmp);
            return res != null ? res.getText() : null;
        } catch (NotFoundException e) {
            return null;
        } catch (Throwable ignored) {
            return null;
        } finally {
            qrReader.reset();
        }
    }

    private void closeCamera() {
        boolean locked = false;
        try {
            locked = cameraLock.tryAcquire(1200, TimeUnit.MILLISECONDS);
            try { if (captureSession != null) captureSession.close(); } catch (Throwable ignored) {}
            captureSession = null;
            try { if (cameraDevice != null) cameraDevice.close(); } catch (Throwable ignored) {}
            cameraDevice = null;
            try { if (imageReader != null) imageReader.close(); } catch (Throwable ignored) {}
            imageReader = null;
            try { if (previewSurface != null) previewSurface.release(); } catch (Throwable ignored) {}
            previewSurface = null;
        } catch (InterruptedException ignored) {
        } finally {
            if (locked) cameraLock.release();
        }
    }

    @Override protected void onResume() {
        super.onResume();
        if (textureView.isAvailable()) ensureCameraPermissionAndOpen();
    }

    @Override protected void onPause() {
        closeCamera();
        stopCameraThread();
        super.onPause();
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        closeCamera();
        stopCameraThread();
        super.onDestroy();
    }

    private static final class ScannerOverlay extends View {
        private final Paint maskPaint = new Paint();
        private final Paint cornerPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint linePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final long startedAt = SystemClock.uptimeMillis();

        ScannerOverlay(android.content.Context ctx) {
            super(ctx);
            maskPaint.setColor(Color.argb(145, 0, 0, 0));
            cornerPaint.setColor(Design.ACCENT);
            cornerPaint.setStyle(Paint.Style.STROKE);
            cornerPaint.setStrokeWidth(Design.dp(ctx, 4));
            cornerPaint.setStrokeCap(Paint.Cap.ROUND);
            linePaint.setColor(Color.argb(210, 99, 229, 111));
            linePaint.setStrokeWidth(Design.dp(ctx, 2));
        }

        @Override protected void onDraw(Canvas c) {
            int w = getWidth();
            int h = getHeight();
            int box = Math.round(Math.min(w, h) * 0.68f);
            float l = (w - box) / 2f;
            float t = (h - box) / 2f;
            float r = l + box;
            float b = t + box;
            c.drawRect(0, 0, w, t, maskPaint);
            c.drawRect(0, b, w, h, maskPaint);
            c.drawRect(0, t, l, b, maskPaint);
            c.drawRect(r, t, w, b, maskPaint);

            float len = box * 0.14f;
            c.drawLine(l, t, l + len, t, cornerPaint);
            c.drawLine(l, t, l, t + len, cornerPaint);
            c.drawLine(r, t, r - len, t, cornerPaint);
            c.drawLine(r, t, r, t + len, cornerPaint);
            c.drawLine(l, b, l + len, b, cornerPaint);
            c.drawLine(l, b, l, b - len, cornerPaint);
            c.drawLine(r, b, r - len, b, cornerPaint);
            c.drawLine(r, b, r, b - len, cornerPaint);

            float phase = ((SystemClock.uptimeMillis() - startedAt) % 2000L) / 2000f;
            float y = t + 12f + (box - 24f) * (phase < 0.5f ? phase * 2f : (1f - phase) * 2f);
            c.drawLine(l + 10f, y, r - 10f, y, linePaint);
            postInvalidateDelayed(33);
        }
    }
}
