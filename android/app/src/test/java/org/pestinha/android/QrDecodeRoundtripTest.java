package org.pestinha.android;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.Result;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeWriter;
import org.junit.Test;
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;

public class QrDecodeRoundtripTest {

    @Test
    public void zxingDecodesPestinhaPairingUriFromYuvLuminance() throws Exception {
        String uri = "pestinha://sync?host=192.168.1.50&port=45820&pin=654321&mode=sync&role=sync";
        QRCodeWriter writer = new QRCodeWriter();
        BitMatrix matrix = writer.encode(uri, BarcodeFormat.QR_CODE, 320, 320);
        int w = matrix.getWidth();
        int h = matrix.getHeight();
        byte[] yPlane = new byte[w * h];
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                yPlane[y * w + x] = matrix.get(x, y) ? (byte) 16 : (byte) 240;
            }
        }
        Map<DecodeHintType, Object> hints = new EnumMap<>(DecodeHintType.class);
        hints.put(DecodeHintType.POSSIBLE_FORMATS, Collections.singletonList(BarcodeFormat.QR_CODE));
        hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
        MultiFormatReader reader = new MultiFormatReader();
        reader.setHints(hints);
        PlanarYUVLuminanceSource source = new PlanarYUVLuminanceSource(yPlane, w, h, 0, 0, w, h, false);
        Result decoded = reader.decodeWithState(new BinaryBitmap(new HybridBinarizer(source)));
        assertNotNull(decoded);
        assertEquals(uri, decoded.getText());
    }
}
