import gzip
import random
from pathlib import Path

import pytest

from pestinha.core.inventory import ITEM_CATALOG, PetInventory, merge_inventory_dicts
from pestinha.core.news_radar import (
    PT_BR_CATEGORIES,
    PT_BR_FEEDS,
    NewsRadarState,
    comment_headline,
    parse_feed_xml,
    safe_https_url,
)
from pestinha.core.pet_computer import (
    DailyReportStore,
    PETOS_APPS,
    build_daily_report,
    compose_melody,
    evaluate_system_health,
    parse_and_run_command,
    weather_mood,
)
from pestinha.core.progression import ACHIEVEMENTS, EVENT_XP
from pestinha.core.shop import (
    EVENT_COINS,
    NOTEBOOK_THEMES,
    SHOP_ITEMS,
    STARTING_COINS,
    PetShopState,
    merge_shop_dicts,
)
from pestinha.core.unified_backup import (
    BRAIN_FILES,
    apply_brain_files_atomic,
    export_bundle,
    merge_unified_bundles,
)


def test_inventory_defaults_and_autonomy(tmp_path: Path):
    inv_path = tmp_path / "inventory.json"
    inv = PetInventory(inv_path)
    assert inv.is_owned("ball") and inv.is_out("ball")
    assert inv.is_owned("notebook") and inv.is_out("notebook")
    assert inv.is_owned("jetpack") and not inv.is_out("jetpack")
    assert not inv.is_owned("laser")
    assert not inv.is_owned("music_box")
    assert inv.is_owned("treat")

    rng = random.Random(42)
    act = inv.decide_action(100.0, ball_idle_s=95.0, emotion="observando", rng=rng)
    assert act == {"action": "stow", "item": "ball", "reason": "idle_ball"}
    assert inv.set_out("ball", False, now_wall=1000.0, auto=True)
    assert not inv.is_out("ball")
    assert inv.total_auto_actions == 1

    inv.set_locked("ball", True)
    assert not inv.set_out("ball", True, now_wall=1010.0, auto=True)
    assert inv.set_out("ball", True, now_wall=1010.0, auto=False)

    inv.set_locked("ball", False)
    inv.set_out("notebook", False, now_wall=1020.0, auto=False)
    act_task = inv.decide_action(200.0, notebook_task_pending=True, rng=rng)
    assert act_task == {"action": "take", "item": "notebook", "reason": "petos_task"}

    act_sleep = inv.decide_action(300.0, asleep=True, rng=rng)
    assert act_sleep is not None and act_sleep["action"] == "stow"

    inv.set_out("ball", False, now_wall=1030.0)
    inv.set_out("notebook", False, now_wall=1030.0)
    act_tidy = inv.decide_action(400.0, mischief_count=3, rng=random.Random(1))
    assert act_tidy is not None and act_tidy["action"] == "tidy_notes"

    inv.save()
    inv2 = PetInventory(inv_path)
    assert inv2.total_auto_actions == inv.total_auto_actions
    assert len(inv2.catalog_status()) == len(ITEM_CATALOG)


def test_inventory_merge():
    a = PetInventory()
    b = PetInventory()
    b.grant("laser")
    b.set_out("laser", True, now_wall=2000.0)
    a.set_out("ball", False, now_wall=1500.0)
    b.set_out("ball", True, now_wall=2500.0)
    merged = PetInventory(raw=merge_inventory_dicts(a.to_dict(), b.to_dict()))
    assert merged.is_owned("laser")
    assert merged.is_out("laser")
    assert merged.is_out("ball")


def test_shop_economy_and_purchases(tmp_path: Path):
    shop_path = tmp_path / "shop.json"
    inv = PetInventory(tmp_path / "inventory.json")
    shop = PetShopState(shop_path)
    assert shop.coins == STARTING_COINS

    res_fail = shop.buy("notebook_gold", inventory=inv)
    assert not res_fail["ok"]

    res_laser = shop.buy("laser", inventory=inv)
    assert res_laser["ok"]
    assert inv.is_owned("laser")
    assert shop.has_item("laser")
    assert shop.coins == STARTING_COINS - 40

    gained = shop.earn("focus_done", count=4)
    assert gained == EVENT_COINS["focus_done"] * 4
    res_theme = shop.buy("notebook_cyber", inventory=inv)
    assert res_theme["ok"]
    assert shop.notebook_theme == "cyberpunk"
    assert shop.equip_notebook_theme("classic")
    assert shop.equip_notebook_theme("cyberpunk")
    assert not shop.equip_notebook_theme("gold")

    before_stock = shop.treats_stock
    assert shop.consume_treat()
    assert shop.treats_stock == before_stock - 1

    shop.save()
    shop2 = PetShopState(shop_path)
    assert shop2.coins == shop.coins
    assert shop2.notebook_theme == "cyberpunk"
    assert len(shop2.catalog_status()) == len(SHOP_ITEMS)
    assert len(NOTEBOOK_THEMES) == 5

    other = PetShopState()
    other.earn("mission_done", count=5)
    other.buy("music_box")
    merged = PetShopState(raw=merge_shop_dicts(shop.to_dict(), other.to_dict()))
    assert merged.has_item("laser") and merged.has_item("music_box")
    assert merged.coins == max(shop.coins, other.coins)


def test_news_radar_100_percent_ptbr_and_security(tmp_path: Path):
    assert len(PT_BR_FEEDS) == 16
    for feed in PT_BR_FEEDS:
        assert feed["language"] == "pt-BR"
        assert feed["category"] in PT_BR_CATEGORIES
        assert safe_https_url(feed["url"]).startswith("https://")

    for bad in (
        "http://g1.globo.com/rss/g1/",
        "https://localhost/feed.xml",
        "https://127.0.0.1/feed.xml",
        "https://user:pass@g1.globo.com/rss",
        "javascript:alert(1)",
    ):
        with pytest.raises(ValueError):
            safe_https_url(bad)

    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>g1</title>
      <item>
        <title>Nova descoberta cientifica no &lt;b&gt;Brasil&lt;/b&gt;</title>
        <link>https://g1.globo.com/ciencia/noticia/teste.ghtml</link>
        <description>&lt;p&gt;Resumo em portugues.&lt;/p&gt;</description>
        <pubDate>Sat, 05 Dec 2026 12:00:00 GMT</pubDate>
      </item>
    </channel></rss>"""
    parsed = parse_feed_xml(rss_xml, "https://g1.globo.com/rss/g1/", publisher="g1", category="Brasil")
    assert len(parsed) == 1
    assert parsed[0]["title"] == "Nova descoberta cientifica no Brasil"
    assert parsed[0]["snippet"] == "Resumo em portugues."

    gz_parsed = parse_feed_xml(gzip.compress(rss_xml), "https://g1.globo.com/rss/g1/", publisher="g1", category="Brasil")
    assert len(gz_parsed) == 1

    atom_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Lancamento de jogo brasileiro</title>
        <link rel="alternate" href="https://br.ign.com/jogo-teste" />
        <summary>Detalhes do lancamento.</summary>
      </entry>
    </feed>"""
    atom_items = parse_feed_xml(atom_xml, "https://br.ign.com/feed.xml", publisher="IGN Brasil", category="Games")
    assert len(atom_items) == 1
    assert atom_items[0]["link"] == "https://br.ign.com/jogo-teste"

    xxe_xml = b"""<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><rss/>"""
    with pytest.raises(ValueError):
        parse_feed_xml(xxe_xml, "https://g1.globo.com/rss/g1/")

    state = NewsRadarState(tmp_path / "news.json")
    res = state.refresh(fetcher=lambda url, publisher="", category="": [
        {
            "title": f"Manchete de {publisher}",
            "link": f"{url}artigo-1",
            "snippet": "Conteudo em PT-BR",
            "date": "2026-12-05",
            "source": url,
            "publisher": publisher,
            "category": category,
            "language": "pt-BR",
        }
    ])
    assert res["ok"] and res["count"] >= 4
    first = state.next_unread(now_wall=5000.0)
    assert first is not None
    msg = comment_headline(first, pet_id="bryan", pet_name="Bryan")
    assert first["title"] in msg
    state.mark_shown(first, now_wall=5000.0)
    assert state.next_unread(now_wall=5010.0) is None
    assert state.next_unread(now_wall=5010.0, force=True) is not None
    state.save()
    reloaded = NewsRadarState(tmp_path / "news.json")
    assert reloaded.total_read == 1


def test_pet_computer_weather_health_melody_report_and_terminal(tmp_path: Path):
    assert len(PETOS_APPS) == 6
    desc_rain, mood_rain = weather_mood(63, 21.0, True)
    assert mood_rain == "rain" and "Chuva" in desc_rain
    _, mood_hot = weather_mood(0, 33.5, True)
    assert mood_hot == "hot"
    _, mood_cold = weather_mood(2, 11.0, True)
    assert mood_cold == "cold"
    _, mood_night = weather_mood(0, 22.0, False)
    assert mood_night == "night"

    h_ok = evaluate_system_health(cpu_pct=25.0, ram_pct=48.0, disk_pct=60.0, battery_pct=80.0, plugged=True)
    assert h_ok["status"] == "saudavel" and not h_ok["alerts"]
    h_crit = evaluate_system_health(cpu_pct=94.0, ram_pct=91.0, disk_pct=95.0, battery_pct=15.0, plugged=False)
    assert h_crit["status"] == "critico" and len(h_crit["alerts"]) == 4

    melody = compose_melody(seed=123, mood="feliz")
    assert len(melody["notes"]) == 9

    report = build_daily_report(
        pet_name="Bryan",
        level=4,
        xp=320,
        coins=85,
        iq=118,
        emotion="feliz",
        water_today=6,
        tasks_done=3,
        tasks_total=4,
        news_read=5,
        focus_sessions=2,
        weather_summary="São Paulo: 24.0°C",
        day_str="2026-12-05",
    )
    assert "Cápsula Diária de Bryan (2026-12-05)" in report["text"]
    store = DailyReportStore(tmp_path / "daily_reports.json")
    store.add_report(report)
    store.save()
    store2 = DailyReportStore(tmp_path / "daily_reports.json")
    assert len(store2.reports) == 1

    calls = []
    handlers = {
        "news": lambda a: calls.append(("news", a)) or "Manchete OK",
        "weather": lambda a: calls.append(("weather", a)) or f"Clima {a}",
        "markets": lambda a: calls.append(("markets", a)) or "USD 5.40",
        "health": lambda a: calls.append(("health", a)) or "CPU 20%",
        "focus": lambda a: calls.append(("focus", a)) or "Foco iniciado",
        "studio": lambda a: calls.append(("studio", a)) or "Melodia tocando",
        "report": lambda a: calls.append(("report", a)) or report["text"],
        "backpack": lambda a: calls.append(("backpack", a)) or "Bolinha fora",
        "take": lambda a: calls.append(("take", a)) or f"Pegando {a}",
        "stow": lambda a: calls.append(("stow", a)) or f"Guardando {a}",
        "coins": lambda a: calls.append(("coins", a)) or "85 Pesticoins",
    }
    assert parse_and_run_command("/ajuda", handlers)["ok"]
    assert parse_and_run_command("/noticias", handlers)["output"] == "Manchete OK"
    assert parse_and_run_command("/clima Curitiba", handlers)["output"] == "Clima Curitiba"
    assert parse_and_run_command("/dolar", handlers)["output"] == "USD 5.40"
    assert parse_and_run_command("/saude", handlers)["output"] == "CPU 20%"
    assert parse_and_run_command("/foco 25", handlers)["output"] == "Foco iniciado"
    assert parse_and_run_command("/tocar", handlers)["output"] == "Melodia tocando"
    assert parse_and_run_command("/relatorio", handlers)["ok"]
    assert parse_and_run_command("/mochila", handlers)["ok"]
    assert parse_and_run_command("/pegar bolinha", handlers)["output"] == "Pegando ball"
    assert parse_and_run_command("/guardar notebook", handlers)["output"] == "Guardando notebook"
    assert parse_and_run_command("/moedas", handlers)["output"] == "85 Pesticoins"
    assert not parse_and_run_command("/inexistente", handlers)["ok"]


def test_unified_backup_includes_v33_files(tmp_path: Path):
    for name in ("inventory.json", "shop.json", "daily_reports.json"):
        assert name in BRAIN_FILES
    assert len(ACHIEVEMENTS) == 34
    assert "news_read" in EVENT_XP and "item_managed" in EVENT_XP

    pet_a = tmp_path / "pet_a"
    pet_b = tmp_path / "pet_b"
    pet_c = tmp_path / "pet_c"
    pet_a.mkdir()
    pet_b.mkdir()
    pet_c.mkdir()

    inv_a = PetInventory(pet_a / "inventory.json")
    shop_a = PetShopState(pet_a / "shop.json")
    shop_a.buy("laser", inventory=inv_a)
    inv_a.save()
    shop_a.save()
    rep_a = DailyReportStore(pet_a / "daily_reports.json")
    rep_a.add_report({"date": "2026-12-05", "text": "Dia A"})
    rep_a.save()

    inv_b = PetInventory(pet_b / "inventory.json")
    shop_b = PetShopState(pet_b / "shop.json")
    shop_b.earn("mission_done", count=3)
    shop_b.buy("music_box", inventory=inv_b)
    inv_b.save()
    shop_b.save()

    bundle_a = export_bundle("bryan", pet_a, origin="pc")
    bundle_b = export_bundle("bryan", pet_b, origin="android")
    merged = merge_unified_bundles(bundle_a, bundle_b)
    apply_brain_files_atomic(pet_c, merged["brain_files"], merge=False)

    inv_c = PetInventory(pet_c / "inventory.json")
    shop_c = PetShopState(pet_c / "shop.json")
    assert inv_c.is_owned("laser") and inv_c.is_owned("music_box")
    assert shop_c.has_item("laser") and shop_c.has_item("music_box")
    assert (pet_c / "daily_reports.json").exists()
