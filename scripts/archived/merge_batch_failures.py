import glob
import json
import math

BATCH_SIZE = 10
INPUT_PATTERN = "batch_failures_*.json"
OUTPUT_PATTERN = "failures_batch_{}.json"

def merge_batches(batch_size=BATCH_SIZE):
    files = sorted(glob.glob(INPUT_PATTERN))
    total_files = len(files)
    num_batches = math.ceil(total_files / batch_size)
    for batch_num in range(num_batches):
        batch_files = files[batch_num * batch_size : (batch_num + 1) * batch_size]
        merged = []
        for file in batch_files:
            with open(file, "r") as f:
                merged.extend(json.load(f))
        output_file = OUTPUT_PATTERN.format(batch_num + 1)
        with open(output_file, "w") as out:
            json.dump(merged, out, indent=2)
        print(f"Batch {batch_num + 1}: {len(batch_files)} files, {len(merged)} entries -> {output_file}")

if __name__ == "__main__":
    merge_batches() 