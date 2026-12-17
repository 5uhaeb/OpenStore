import pytest
from repo2app.parity_gate import evaluate_conversion

def record(**changes):
    r=dict(id="weather",status="equivalent",source_evidence="upstream-01",target_evidence="apk-01",equivalence_evidence="compare-01",license_evidence="license-01",license_status="cleared",device_tested=True,configured=True)
    r.update(changes)
    return r

def metrics(initial,installed,download,scope="same-use"):
    return dict(scope_id=scope,initial_bytes=initial,installed_bytes=installed,required_download_bytes=download,peak_ram_bytes=50,network_bytes=10)

def test_missing_feature_never_passes():
    r=evaluate_conversion([record()],original_ids=["weather","voice"])
    assert r["verified"]==1 and not r["parity_pass"] and r["gaps"][0]["id"]=="voice"

@pytest.mark.parametrize("changes",[{"status":"partial"},{"configured":False},{"device_tested":False},{"license_status":"unknown"},{"equivalence_evidence":""}])
def test_placeholders_and_unverified_replacement_fail(changes):
    assert not evaluate_conversion([record(**changes)],original_ids=["weather"])["parity_pass"]

def test_download_shift_is_not_optimization():
    r=evaluate_conversion([record()],original_ids=["weather"],baseline=metrics(1000,1000,0),candidate=metrics(50,50,950))
    assert r["parity_pass"] and r["optimization"]["initial_ratio"]==20 and not r["release_pass"]

def test_same_scope_and_verified_tenfold():
    r=evaluate_conversion([record()],original_ids=["weather"],baseline=metrics(1000,1200,0),candidate=metrics(100,100,20))
    assert r["release_pass"]
    r=evaluate_conversion([record()],original_ids=["weather"],baseline=metrics(1000,1200,0),candidate=metrics(100,100,20,"different"))
    assert not r["release_pass"]

def test_duplicate_or_invented_id_rejected():
    with pytest.raises(ValueError):evaluate_conversion([record(),record()],original_ids=["weather"])
    with pytest.raises(ValueError):evaluate_conversion([record(id="invented")],original_ids=["weather"])
