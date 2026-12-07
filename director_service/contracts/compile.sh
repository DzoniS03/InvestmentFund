#!/usr/bin/env bash
# Recompiles OrderVote.sol and regenerates OrderVote.json (abi + bytecode).
# Run this after editing OrderVote.sol, then rebuild/redeploy director-service.
set -euo pipefail

cd "$(dirname "$0")"

rm -rf output
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd):/sources" ethereum/solc:0.8.18 \
    -o /sources/output --abi --bin --overwrite /sources/OrderVote.sol

python -c "
import json

with open('output/OrderVote.abi') as f:
    abi = json.load(f)

with open('output/OrderVote.bin') as f:
    bytecode = f.read().strip()
    if not bytecode.startswith('0x'):
        bytecode = '0x' + bytecode

artifact = {'contractName': 'OrderVote', 'abi': abi, 'bytecode': bytecode}

with open('OrderVote.json', 'w') as f:
    json.dump(artifact, f, indent=2)
"

rm -rf output
echo "Wrote OrderVote.json. Now rebuild the director-service image and redeploy."
