import subprocess,sys,pathlib,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]/"skills"/"yichen-research"
def cli(data):
 with tempfile.NamedTemporaryFile("wb",suffix=".json",delete=False) as f:f.write(data);p=f.name
 r=subprocess.run([sys.executable,"scripts/run.py","--tier","free","aggregate",p],cwd=ROOT,capture_output=True,text=True);return r.returncode,r.stdout+r.stderr
def test_bom_accepted():
 rc,out=cli(b"\xef\xbb\xbf"+b'{"items":[]}');assert rc==0,out
def test_nan_rejected():
 rc,out=cli(b'{"items":[],"x":NaN}');assert rc==2 and "Invalid JSON constant" in out,out
def test_count_mismatch():
 rc,out=cli(b'{"items":[],"count":5}');assert rc==2,out
if __name__=="__main__":
 test_bom_accepted();test_nan_rejected();test_count_mismatch();print("3/3 ok")
