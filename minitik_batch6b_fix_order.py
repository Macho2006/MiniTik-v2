from pathlib import Path
from datetime import datetime
import shutil
import sys

path = Path("main.py")
source = path.read_text()

start = "    # ===== MINITIK BATCH 6B LIVE SAFETY ====="
end = "    # ===== END MINITIK BATCH 6B LIVE SAFETY ====="

if source.count(start) != 1 or source.count(end) != 1:
    sys.exit("ERROR: Could not uniquely locate the Batch 6B database block.")

a = source.index(start)
b = source.index(end, a) + len(end)

block = source[a:b]
source_without_block = source[:a] + source[b:]

anchor = '    c.execute("""CREATE TABLE IF NOT EXISTS live_comments'

if source_without_block.count(anchor) != 1:
    sys.exit("ERROR: Could not uniquely locate the live_comments table.")

backup = Path("backups") / (
    "batch6b_order_fix_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup.mkdir(parents=True)
shutil.copy2(path, backup / "main.py")

position = source_without_block.index(anchor)
source_without_block = (
    source_without_block[:position] +
    block + "\n\n" +
    source_without_block[position:]
)

path.write_text(source_without_block)

print("Moved live_reports creation after live_sessions.")
print("Backup:", backup)
