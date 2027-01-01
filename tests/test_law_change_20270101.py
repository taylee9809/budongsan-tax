"""2027-01-01 시행 개정 반영 검증 — 상수표 연도 분기·양도세 한시 완화·일몰 연장.

기대값은 법제처 원문(소득세법 법률 제22151호·종합부동산세법 제22153호, 2026.12.22. 공포)에서 손으로 옮긴 것이다.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import tax_judgment as tj  # noqa: E402
import tax_params as tp  # noqa: E402
from law_watch import pick_latest  # noqa: E402
from tax_server import calc_transfer_tax  # noqa: E402

BASE = dict(purchase_price=500_000_000, sale_price=800_000_000, holding_years=5, necessary_expenses=0,
            long_term_deduction_rate=0)   # 과세표준 2억9,750만 → 기본 38%·누진공제 1,994만


@pytest.mark.parametrize("key", [
    "양도세.기본세율표", "양도세.단기세율", "양도세.미등기세율", "양도세.기본공제", "양도세.중과.가산세율",
    "양도세.고가주택기준", "양도세.장특공제.일반", "취득세.표준세율", "취득세.주택유상.구간",
    "농특세.취득세분.세율", "상증세.세율표", "증여세.증여재산공제", "상증세.신고세액공제율"])
def test_2027_verified_not_estimated(key):
    row = tp.get_row(key, 2027)
    assert 2027 in row["검증연도"] and not row.get("추정")


@pytest.mark.parametrize("key", [
    "종부세.주택.기본공제", "종부세.주택.세율표.2주택이하", "종부세.주택.세율표.3주택이상",
    "종부세.세액공제.보유", "종부세.세액공제.합계한도", "종부세.주택.공정시장가액비율"])
def test_jongbu_2027_refused_with_amendment_note(key):
    with pytest.raises(tp.ParamNotVerified, match="22153"):
        tp.get_param(key, 2027)
    assert tp.get_param(key, 2026) is not None


def test_non_business_land_surcharge_by_year():
    assert tp.get_param("양도세.비사업용토지.가산세율", 2027) == 0.1
    assert tp.get_param("양도세.비사업용토지.가산세율", 2028) == 0.2
    with pytest.raises(tp.ParamNotVerified):
        tp.get_param("양도세.비사업용토지.가산세율", 2029)
    kw = dict(purchase_price=0, sale_price=102_500_000, holding_years=3, necessary_expenses=0,
              asset_type="비사업용토지", long_term_deduction_rate=0)
    assert calc_transfer_tax(year=2027, **kw)["양도소득세"] == 29_560_000   # 2,416만 + 1,200만×45%
    assert calc_transfer_tax(year=2028, **kw)["양도소득세"] == 39_560_000   # 개정 표: 3,296만 + 1,200만×55%


def test_long_term_deduction_stops_in_2028():
    assert tp.get_param("양도세.장특공제.일반", 2027) == tp.get_param("양도세.장특공제.일반", 2026)
    with pytest.raises(tp.ParamNotVerified, match="장기거주"):
        tp.get_param("양도세.장특공제.일반", 2028)
    with pytest.raises(ValueError, match="장기거주"):
        calc_transfer_tax(500_000_000, 800_000_000, 10, 0, 2028, long_term_deduction_rate=0.2)


@pytest.mark.parametrize("year,count,eligible,rate", [
    (2027, 2, None, 0.58), (2027, 2, True, 0.43), (2027, 3, True, 0.48), (2027, 3, False, 0.68),
    (2028, 2, True, 0.48), (2028, 3, True, 0.53), (2026, 2, True, 0.58)])
def test_heavy_relief_104_8(year, count, eligible, rate):
    r = calc_transfer_tax(year=year, heavy_home_count=count, heavy_relief_eligible=eligible, **BASE)
    assert abs(r["적용세율(기본+중과)"] - rate) < 1e-9
    if year == 2027 and eligible is None:
        assert any("미판정" in w for w in r["경고"])
    if eligible is False or year == 2026:
        assert "경고" not in r


def test_heavy_relief_amount_and_short_term_comparison():
    r = calc_transfer_tax(year=2027, heavy_home_count=2, heavy_relief_eligible=True, **BASE)
    assert r["양도소득세"] == 297_500_000 * 43 // 100 - 19_940_000
    r = calc_transfer_tax(year=2027, heavy_home_count=2, heavy_relief_eligible=True, **dict(BASE, holding_years=1.5))
    assert r["적용세율(기본+중과)"] == 0.6      # §104⑨ — 보유 2년 미만은 단기세율과 비교해 큰 쪽


def test_long_residence_home_basic_deduction():
    r = calc_transfer_tax(1_000_000_000, 1_500_000_000, 12, 0, 2027, long_term_deduction_rate=0,
                          long_residence_home=True)
    assert r["기본공제"] == 25_000_000 and r["과세표준"] == 475_000_000
    with pytest.raises(ValueError, match="30억"):
        calc_transfer_tax(2_000_000_000, 3_100_000_000, 12, 0, 2027, long_term_deduction_rate=0,
                          long_residence_home=True)
    with pytest.raises(tp.ParamNotVerified):
        calc_transfer_tax(1_000_000_000, 1_500_000_000, 12, 0, 2026, long_term_deduction_rate=0,
                          long_residence_home=True)


def test_sunset_extensions():
    r = tj.judge_second_home_exclusion("준공후미분양주택", "2027-03-01", 0, exclusive_area_m2=84.0,
                                       acquisition_price=600_000_000)
    assert r["주택수제외"]
    assert not tj.judge_second_home_exclusion("준공후미분양주택", "2028-01-02", 0, exclusive_area_m2=84.0,
                                              acquisition_price=600_000_000)["주택수제외"]
    r = tj.judge_second_home_exclusion("인구감소지역주택", "2027-01-05", 500_000_000)
    assert r["주택수제외"] and any("미개정" in f for f in r.get("플래그", []))
    assert not tj.judge_second_home_exclusion("인구감소지역주택", "2030-01-02", 500_000_000)["주택수제외"]
    assert tj.SMALL_HOUSE_SUNSET_YEAR == 2029


def test_law_watch_picks_latest_promulgation():
    hits = [{"법령일련번호": "283635", "공포일자": "20260227", "시행일자": "20270101", "제개정구분명": "일부개정"},
            {"법령일련번호": "292121", "공포일자": "20261201", "시행일자": "20261203", "제개정구분명": "타법개정"}]
    assert pick_latest(hits)["mst"] == "292121"
