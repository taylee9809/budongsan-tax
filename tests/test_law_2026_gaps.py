"""2026 개정 대조(2026-12-07)에서 찾은 노드 누락 — 새 업종 코드·기금 명칭."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _run(facts):
    import node_mst_check as m
    m.load_nodes()
    from tax_nodes.engine import 실행
    return 실행(facts, 2026, 세목="")


def test_jeju_investment_accepts_renewable_hydrogen_code():
    ctx = _run({"제주투자_호": "1", "제주투자_업종": "재생에너지수소발전", "투자금액_달러": 6_000_000})
    assert ctx.값("조특_116의15_기준")["충족"] is True
    old = _run({"제주투자_호": "1", "제주투자_업종": "신재생발전", "투자금액_달러": 6_000_000})
    assert old.값("조특_116의15_기준")["충족"] is True          # 종전 코드도 받는다


def test_opportunity_zone_accepts_renewable_hydrogen_code():
    assert _run({"업종": "재생에너지·수소 발전사업"}).값("조특_영116의36_감면대상업종") is True
    assert _run({"업종": "신재생에너지 발전사업"}).값("조특_영116의36_감면대상업종") is True


def test_gift_exempt_fund_list_includes_korea_us_strategic_fund():
    import node_mst_check as m
    assert "한미전략투자기금" in m.load_nodes()["상속세및증여세법시행령-35"].원문
