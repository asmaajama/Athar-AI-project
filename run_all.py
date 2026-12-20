"""Reproduce every result in the report, in order, then recompute and list every quoted number.
Run: python run_all.py   (about 1 minute). Writes report_numbers.md."""
import subprocess, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
steps = [("athar_sim.py", "outputs/run_output.txt"), ("run_urban.py", "outputs_v2/run_output.txt"),
         ("saudi.py", None), ("extra_tests/extra_tests.py", "extra_tests/extra_tests_output.txt"),
         ("extra_tests/storage_loss_test.py", "extra_tests/storage_loss_output.txt"),
         ("verify.py", "verify_output.txt"), ("report_numbers.py", None)]
for script, log in steps:
    print(f"== {script}", flush=True)
    r = subprocess.run([sys.executable, os.path.join(HERE, script)], cwd=HERE, capture_output=True, text=True)
    if log:
        open(os.path.join(HERE, log), "w").write(r.stdout)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(f"{script} failed")
print("done: see report_numbers.md and verify_output.txt")
