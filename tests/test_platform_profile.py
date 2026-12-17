import hashlib,pytest
from repo2app.platform_profile import stage_profile

def test_profile_preimages_and_source_preservation(tmp_path):
    s=tmp_path/"src";s.mkdir();(s/"a.txt").write_bytes(b"old");(s/"b.txt").write_bytes(b"drop")
    h=lambda b:hashlib.sha256(b).hexdigest()
    dest=tmp_path/"out"
    with pytest.raises(ValueError):stage_profile(s,dest,remove={"b.txt":"0"*64},replace={},add={},approved=True)
    assert not dest.exists()
    r=stage_profile(s,dest,remove={"b.txt":h(b"drop")},replace={"a.txt":(h(b"old"),b"new")},add={"c.txt":b"new asset"},approved=True)
    assert (s/"a.txt").read_bytes()==b"old" and (s/"b.txt").exists()
    assert (dest/"a.txt").read_bytes()==b"new" and not (dest/"b.txt").exists()
    assert (dest/"c.txt").read_bytes()==b"new asset" and r["requires_target_runtime_validation"]
    with pytest.raises(ValueError):stage_profile(s,tmp_path/"bad",remove={},replace={},add={"../escape":b"x"},approved=True)
