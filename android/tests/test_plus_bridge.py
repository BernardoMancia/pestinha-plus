import json
import tempfile
import unittest
from pathlib import Path

import android_brain as ab


class AndroidPlusBridgeTest(unittest.TestCase):
    def test_progression_studio_chat_unified_backup_and_lan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = root / "memory" / "bryan"
            custom = root / "custom_pets"

            ev = json.loads(ab.progression_event(str(mem), "caress", "carinho"))
            self.assertGreater(ev["state"]["xp"], 0)
            st = json.loads(ab.progression_status(str(mem)))
            self.assertEqual(len(st["catalog"]), 16)

            created = json.loads(ab.create_custom_pet(str(custom), json.dumps({
                "nome": "Pipoca",
                "descricao": "Pet alegre",
                "cores": {"moldura": "#ff8800", "olho": "#ffff66"},
                "acessorios": ["coroa"],
                "frases": ["Oi pipoca!"],
            })))
            self.assertEqual(created["id"], "pipoca")
            listed = json.loads(ab.list_custom_pets_api(str(custom)))
            self.assertIn("pipoca", listed)

            chat = json.loads(ab.chat_reply("{}", "bryan", "Bryan", "Oi, tudo bem?", '{"emotion":"feliz"}'))
            self.assertEqual(chat["provider"], "offline")
            self.assertTrue(len(chat["reply"]) > 5)

            bryan_def = (Path(__file__).resolve().parents[1] / "pets/bryan.json").read_text(encoding="utf-8")
            brain = ab.AndroidBrain(str(mem), bryan_def)
            brain.event("caress")
            brain.tick(0.2)
            brain.save()
            exported = ab.export_unified_v2("bryan", str(mem), bryan_def, '{"moldura":"#112233"}', '{"hydration_cups":4}', str(custom))
            parsed_bk = json.loads(exported)
            self.assertEqual(parsed_bk["format"], "pestinha-plus")
            self.assertEqual(parsed_bk["version"], 2)
            self.assertIn("pipoca", parsed_bk["custom_pets"])

            dest = root / "restored" / "bryan"
            dest_custom = root / "restored_custom"
            applied = json.loads(ab.validate_and_apply_unified(exported, str(dest), str(dest_custom), "bryan"))
            self.assertEqual(applied["pet_id"], "bryan")
            self.assertTrue((dest / "nervous.json").is_file())
            self.assertTrue((dest_custom / "pipoca.json").is_file())

            qr = json.loads(ab.qr_matrix_json("pestinha://sync?host=127.0.0.1&port=45820&pin=123456"))
            self.assertIn(len(qr), (21, 25, 29, 33, 37, 41))
            info = json.loads(ab.start_lan_server_api("teleport", "send", exported))
            try:
                pulled = json.loads(ab.lan_pull_api(f"127.0.0.1:{info['port']}", info["pin"]))
                self.assertTrue(pulled["ok"])
                self.assertEqual(pulled["bundle"]["pet_id"], "bryan")
            finally:
                ab.stop_lan_server_api()


if __name__ == "__main__":
    unittest.main()
