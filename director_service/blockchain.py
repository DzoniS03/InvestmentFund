import json
import os
import threading
import time

BLOCKCHAIN_ENABLED = os.getenv("BLOCKCHAIN_ENABLED", "false").strip().lower() == "true"
GANACHE_URL = os.getenv("GANACHE_URL", "http://localhost:8545")
POLL_INTERVAL_SECONDS = 2

_web3 = None
_contract_abi = None
_contract_bytecode = None
_deployer_account = None

_tracked_lock = threading.Lock()
_tracked_contracts = {}


def _load_contract_artifact():
    artifact_path = os.path.join(os.path.dirname(__file__), "contracts", "OrderVote.json")
    with open(artifact_path) as artifact_file:
        return json.load(artifact_file)


def init_blockchain():
    global _web3, _contract_abi, _contract_bytecode, _deployer_account

    if not BLOCKCHAIN_ENABLED:
        return

    from web3 import Web3

    artifact = _load_contract_artifact()
    _contract_abi = artifact["abi"]
    _contract_bytecode = artifact["bytecode"]

    web3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    connected = False
    while not connected:
        try:
            _deployer_account = web3.eth.accounts[0]
            connected = True
        except Exception:
            time.sleep(1)

    _web3 = web3


def deploy_vote_contract(voters):
    contract = _web3.eth.contract(abi=_contract_abi, bytecode=_contract_bytecode)
    tx_hash = contract.constructor(voters).transact({"from": _deployer_account})
    receipt = _web3.eth.wait_for_transaction_receipt(tx_hash)
    contract_address = receipt.contractAddress

    deployed = _web3.eth.contract(address=contract_address, abi=_contract_abi)
    approve_transaction = {
        "to": contract_address,
        "data": deployed.encodeABI(fn_name="approve"),
        "value": 0,
    }
    reject_transaction = {
        "to": contract_address,
        "data": deployed.encodeABI(fn_name="reject"),
        "value": 0,
    }

    return approve_transaction, reject_transaction, contract_address


def track_contract(address, order, on_finalized):
    with _tracked_lock:
        _tracked_contracts[address] = {"order": order, "on_finalized": on_finalized}


def _poll_loop():
    while True:
        time.sleep(POLL_INTERVAL_SECONDS)
        with _tracked_lock:
            addresses = list(_tracked_contracts.keys())

        for address in addresses:
            deployed = _web3.eth.contract(address=address, abi=_contract_abi)
            if not deployed.functions.finished().call():
                continue

            approved = deployed.functions.approved().call()
            with _tracked_lock:
                entry = _tracked_contracts.pop(address, None)
            if entry is not None:
                entry["on_finalized"](address, entry["order"], approved)


def start_finalizer_thread():
    if not BLOCKCHAIN_ENABLED:
        return
    threading.Thread(target=_poll_loop, daemon=True).start()
