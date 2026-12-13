# Chaos tests: what broke and what changed

rag-mini runs on a local Kubernetes cluster (kind: one control plane, two workers) with three gateway pods, three RAG API pods and two web pods. Parts of it were killed under traffic, and the traces in Jaeger showed what users would have noticed.

| Test | Result |
|---|---|
| Kill all three RAG API pods at once | Answered, but one request took 66 s. Fixed, see below |
| Kill them again while the LLM is writing an answer | Answered by a new pod on the last allowed attempt. Retries increased |
| Stop a worker node for 3 minutes | About 200 requests, all answered |
| kube-monkey: 8 random pods in 5 minutes | No failed requests in the traces |
| Ollama not running | **Every question fails.** Still a single point of failure |

## What the traces showed

### A retry that hung for 60 seconds

After all RAG API pods were killed, new ones were ready within 10 seconds, but the user waited 66. The trace showed one retry lasting exactly 60 s, and its stack trace showed it was still waiting for a connection. The only limit that applied was the 60 s attempt timeout, which is that long because LLM answers are slow.

**Change:** a separate 2 s connect timeout in the gateway. Connecting should be fast even when the answer is slow. A unit test covers a connection that never completes.

### Saved by the last attempt

With the pods killed mid-answer, the gateway tried four times and only the fourth reached a ready pod. A slightly shorter random wait would have meant an error.

**Change:** five retries instead of three, with waits capped at about 5 s, so the gateway keeps trying for longer than a pod needs to start.

### Finding the pod that died

A span is sent only when it ends, so a killed pod never reports the request it was working on. The short `embed` and `search` steps finish before the long LLM call, so they do get sent. Every span carries the pod name, pod UID and node name, and those two spans without a parent identify the pod that died.

### Losing a node

Kubernetes needed 49 s to mark the stopped node as not ready. By default it then waits another 5 minutes before replacing the pods.

**Changes, made before this test:** pods are spread evenly across the nodes, and pods from a lost node are replaced after 30 s.

## What is still weak

- **Ollama runs as one copy outside the cluster.** Replicas and retries can't help when every pod depends on the same missing service.
- **Retries can add load.** When the model was loading, the first answer took longer than 60 s. The gateway retried while the first pod was still working, so the GPU did the same job twice.
- **The node test was lenient.** The test client reused one connection, which happened to go to a healthy gateway. New connections could still reach a dead gateway pod in the first 49 s.
- **kube-monkey is gentle.** It gives pods 5 s to finish, which is enough for the short test requests but not for an LLM answer.
- **Jaeger keeps traces in memory.** Restarting its pod deletes them.

## Run the tests yourself

Start the cluster as described in the [README](README.md#run-on-kubernetes), then keep traffic going in one terminal:

```powershell
.\k8s\request-loop.ps1
```

```powershell
# Kill every RAG API pod without letting it finish
kubectl delete pod -n rag-mini -l app=rag-api --force --grace-period=0

# Stop a node, then bring it back
docker stop rag-mini-worker2
docker start rag-mini-worker2

# Random kills: install kube-monkey (only logs at first), turn it on, turn it off
kubectl apply -f k8s/kube-monkey.yaml
kubectl set env -n rag-mini deployment/kube-monkey KUBEMONKEY_DRY_RUN=false
kubectl set env -n rag-mini deployment/kube-monkey KUBEMONKEY_DRY_RUN-
```
