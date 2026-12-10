import subprocess
import time
import json
import uuid
from pathlib import Path

OUT = Path("evidence/m3")
OUT.mkdir(parents=True, exist_ok=True)

def run(*args):
    return subprocess.check_output(args, text=True).strip()

def primary(*args):
    return run("docker", "compose", "exec", "-T",
               "redis", "redis-cli", *args)

replica = "fanfest-m3-replica"
key = "m3:replication:" + str(uuid.uuid4())

def secondary(*args):
    return run("docker", "exec", replica,
               "redis-cli", *args)

def wait_value(expected):
    for _ in range(60):
        try:
            if secondary("GET", key) == expected:
                return True
        except subprocess.CalledProcessError:
            pass
        time.sleep(1)
    return False

container = run("docker", "compose", "ps", "-q", "redis")

network = run(
    "docker", "inspect", "-f",
    "{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}",
    container
)

image = run("docker", "inspect", "-f",
            "{{.Config.Image}}", container)

run("docker", "run", "-d",
    "--name", replica,
    "--network", network,
    image, "redis-server",
    "--replicaof", "redis", "6379")

results = {}

try:
    primary("SET", key, "initial-value")

    synced = wait_value("initial-value")

    results["initial_sync"] = {
        "expected": "initial-value",
        "replica_value": secondary("GET", key),
        "primary_info": primary("INFO", "replication"),
        "replica_info": secondary("INFO", "replication"),
        "result": "PASS" if synced else "FAIL"
    }

    print("R01 Initial replication:",
          results["initial_sync"]["result"])

    run("docker", "stop", replica)

    primary("SET", key, "updated-during-outage")
    outage_value = primary("GET", key)

    results["replica_outage"] = {
        "primary_value": outage_value,
        "primary_info": primary("INFO", "replication"),
        "result": "PASS" if outage_value ==
                  "updated-during-outage" else "FAIL"
    }

    print("R02 Replica outage:",
          results["replica_outage"]["result"])

    run("docker", "start", replica)

    recovered = wait_value("updated-during-outage")

    results["replica_recovery"] = {
        "replica_value": secondary("GET", key),
        "replica_info": secondary("INFO", "replication"),
        "result": "PASS" if recovered else "FAIL"
    }

    print("R03 Replica recovery:",
          results["replica_recovery"]["result"])

    primary("SAVE")

    run("docker", "compose", "restart", "redis")

    persisted = False

    for _ in range(60):
        try:
            if primary("GET", key) == "updated-during-outage":
                persisted = True
                break
        except subprocess.CalledProcessError:
            pass
        time.sleep(1)

    results["primary_persistence"] = {
        "explicit_save": True,
        "primary_value": primary("GET", key),
        "persistence_info": primary("INFO", "persistence"),
        "result": "PASS" if persisted else "FAIL"
    }

    print("R04 Primary persistence:",
          results["primary_persistence"]["result"])

finally:
    (OUT / "redis-replication.json").write_text(
        json.dumps(results, indent=2)
    )
    primary("DEL", key)
    run("docker", "rm", "-f", replica)

print("Redis experiments completed.")
print("Evidence saved in evidence/m3/redis-replication.json")
