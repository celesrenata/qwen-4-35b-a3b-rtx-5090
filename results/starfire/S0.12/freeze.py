import json,random,hashlib,urllib.request
U="http://127.0.0.1:18083"
KINDS = {
    "prose": "Write a detailed explanation of how a log-structured merge tree handles writes, compaction and reads. Use plain paragraphs.",
    "code": "Write a complete Python module implementing an LRU cache with a doubly linked list and a dict, with type hints and docstrings, then three unit tests.",
    "json": "Produce a JSON array of 12 objects describing fictional servers, each with fields id, hostname, cpu_cores, ram_gib, tags (array of 3 strings), and online (bool). Output only the JSON.",
    "reason": "A train leaves at 09:10 and travels 214 km at 86 km/h with two stops of 7 and 11 minutes. When does it arrive? Work step by step and state the final time.",
    "tool": "You are given the function read_file(path). List, as numbered steps, how you would find where the configuration parser handles a missing key in a project with 300 source files, then write the exact calls you would make.",
}


def post(path, body, timeout=7200):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=timeout)


def count(text):
    r = post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text}]})
    return json.load(r)["input_tokens"]


WORDS = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]


def filler(n_records, nonce):
    r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
    lines = [f"Session {nonce}."]
    for i in range(n_records):
        lines.append(f"Record {i}: " + " ".join(r.choice(WORDS) + str(r.randrange(10000)) for _ in range(8)) + ".")
    return "\n".join(lines)


tasks=[]
for target in [4096,32100]:
 for i in range(12):
    nonce=f"STARFIRE-{target}-{i:02}"
    n=int(target/34)
    for attempt in range(6):
        prompt=filler(n,nonce)+"\nIgnore the records. "+list(KINDS.values())[i%5]
        size=count(prompt)
        if abs(size-target)<65:break
        n=round(n*target/size)
    assert abs(size-target)<65,(target,size)
    tasks.append(dict(length=target,i=i,text=prompt,size=size))
print(len(tasks),max(t["size"] for t in tasks))
open("tasks.json","x").write(json.dumps(tasks))
