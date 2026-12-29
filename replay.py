"""Optional offline checks with NumPy 2.x. Work on a temporary copy of the data."""
import tempfile,shutil,sys,subprocess,zipfile
from pathlib import Path
from verify import ROOT,verify_release
def replay():
    verify_release()
    with tempfile.TemporaryDirectory(prefix='admission-') as d:
        tmp=Path(d)
        def run(work,*args):
            print('Running',work,*map(str,args),flush=True)
            subprocess.run([sys.executable,'-B',*args],cwd=tmp/work,check=True)
        shutil.copytree(ROOT/'companion',tmp/'companion')
        shutil.copytree(ROOT/'marker_excerpts',tmp/'marker_excerpts')
        loc={}
        for i in range(6,11):
            z,=(ROOT/'archives'/str(i).zfill(2)).glob('*.zip')
            loc[i]=tmp/z.stem
            with zipfile.ZipFile(z) as archive:
                if any(not (loc[i]/n).resolve().is_relative_to(loc[i]) for n in archive.namelist()):raise ValueError(z)
                archive.extractall(loc[i])
            shutil.copyfile(z,tmp/z.name)
        run('marker_excerpts','verify.py')
        run(loc[6]/'review_plan','reproduce.py')
        run(loc[6]/'review_plan','independent_check.py')
        run(loc[6]/'radio_reassignment','verify_b039.py')
        run(loc[6]/'full_swaps','verify_evidence.py')
        run(loc[6]/'full_swaps','check_timing.py')
        run(loc[7],'verify.py',loc[6].with_suffix('.zip'))
        run(loc[8],'timing/audit.py')
        run(loc[8],'size/verify.py')
        run(loc[9],'analysis/star/verify_star.py')
        run(loc[9]/'analysis/metadata','quick_check.py')
        run(loc[10],'compare_outcomes.py','.')
        run(loc[10],'replay_packets.py')
        run(loc[10],'paired_uncertainty.py',loc[10].with_suffix('.zip'))
        run('companion/four_owners','check.py','--plan',loc[6]/'review_plan')
        run('companion/receiver_activity','repeat_cost.py',loc[10].with_suffix('.zip'))
        run('companion/receiver_activity','admission_radio.py','--source',ROOT/'archives/01/evidence-01-01.zip')
        for sub,cmd in [('paired_receiver','reproduce.py'),('ap_schedules','recalculate.py'),('ap_schedules','check_schedules.py'),('background','account.py --check'),('slots','check_positions.py'),('periodic_check','recalculate.py'),('ratios','compare.py --check'),('copy_replay','check.py'),('copy_replay','leave_one_out.py'),('operating_point','check.py'),('ring_radio','recount.py'),('ring_radio','replay.py')]:
            run('companion/'+sub,*cmd.split())
        print('PASS: optional saved-data checks')
if __name__=='__main__':replay()
