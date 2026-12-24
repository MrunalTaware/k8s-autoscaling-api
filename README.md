# Containerized API on Kubernetes with Autoscaling

A Python REST API (FastAPI) packaged with Docker and deployed on a local Kubernetes cluster (Minikube). It uses Deployments, Services, Ingress, ConfigMaps, Secrets and a Horizontal Pod Autoscaler (HPA). I tested autoscaling, rolling updates and rollbacks under load.

**Tech stack:** Python, FastAPI, Docker, Kubernetes, Minikube, Traefik Ingress.

## Architecture

```
Browser / load test
        |
  Ingress (Traefik)
        |
  Service (k8s-api-service)
        |
  Pods (2 to 6 copies of the API)  <--- HPA scales them using CPU use
```

| Kubernetes object | File | Purpose |
|---|---|---|
| ConfigMap | `k8s/configmap.yaml` | Non-secret settings (`APP_MESSAGE`) |
| Secret | `k8s/secret.yaml.example` | Private values (`API_KEY`) |
| Deployment | `k8s/deployment.yaml` | Runs 2 Pods, rolling updates, health probes |
| Service | `k8s/service.yaml` | One stable address for all Pods |
| Ingress | `k8s/ingress.yaml` | Access from outside the cluster |
| HPA | `k8s/hpa.yaml` | Scales between 2 and 6 Pods at 50% CPU |

## API endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Message (from ConfigMap), app version and the Pod name that answered |
| `GET /health` | Health check used by the readiness and liveness probes |
| `GET /load` | CPU-heavy calculation, used to trigger autoscaling |
| `GET /secure` | Needs the header `x-api-key` (value comes from the Secret) |

## Project structure

```
k8s-autoscaling-api/
├── app/
│   ├── main.py
│   └── requirements.txt
├── k8s/
│   ├── configmap.yaml
│   ├── secret.yaml.example
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── ingress.yaml
│   └── hpa.yaml
├── scripts/
│   └── load_test.py
├── docs/images/          (screenshots)
├── Dockerfile
├── .dockerignore
└── .gitignore
```

## How to run it (Windows, Docker Desktop, Minikube)

Prerequisites: Docker Desktop, Minikube v1.39 or newer, kubectl, Python 3.10+.

1. **Start the cluster**
   ```powershell
   minikube start --driver=docker --cpus=2 --memory=3072
   ```
2. **Build the image and load it into the cluster**
   ```powershell
   docker build -t k8s-autoscaling-api:1.0 .
   minikube image load k8s-autoscaling-api:1.0
   ```
3. **Create your Secret file** (the real `secret.yaml` is not uploaded to GitHub)
   ```powershell
   Copy-Item k8s\secret.yaml.example k8s\secret.yaml
   ```
4. **Deploy**
   ```powershell
   kubectl apply -f k8s/configmap.yaml
   kubectl apply -f k8s/secret.yaml
   kubectl apply -f k8s/deployment.yaml
   kubectl apply -f k8s/service.yaml
   kubectl get pods
   ```
5. **Enable Ingress (Traefik) and metrics**
   ```powershell
   minikube addons enable traefik
   minikube addons enable metrics-server
   kubectl apply -f k8s/ingress.yaml
   kubectl apply -f k8s/hpa.yaml
   ```
6. **Open the route to your laptop** (keep this terminal running)
   ```powershell
   minikube tunnel
   ```
   Then open `http://127.0.0.1`.

Note: the NGINX ingress controller was retired in March 2026, so this project uses Traefik, which Minikube recommends.

## Autoscaling test

Watch the autoscaler in one terminal and run the load test in another:

```powershell
kubectl get hpa k8s-api-hpa --watch
python scripts\load_test.py
```

The load test sends parallel requests to `/load` for 3 minutes (10 threads by default). Result: **918 requests, 0 failed**. CPU rose to about 246% of the target, and the HPA scaled the Deployment from 2 to 6 Pods. After the load stopped it scaled back down to 2.

![HPA scaling](docs/images/hpa-scaling.png)
![HPA events](docs/images/hpa-events.png)
![Load test result](docs/images/load-test.png)

## Rolling update and rollback

I released version 2.0 while sending traffic every 0.5 seconds. Kubernetes replaced the Pods one at a time (`maxSurge: 1`, `maxUnavailable: 0`), and the readiness probe made sure traffic only reached healthy Pods. Both versions answered during the update.

```powershell
kubectl set image deployment/k8s-api api=k8s-autoscaling-api:2.0
kubectl rollout status deployment/k8s-api
kubectl rollout undo deployment/k8s-api
kubectl rollout history deployment/k8s-api
```

![New Pods start before old Pods stop](docs/images/rolling-update-pods.png)
![Traffic during the update](docs/images/rolling-update-traffic.png)
![Rollout status](docs/images/rollout-status.png)
![Traffic during the rollback](docs/images/rollback-traffic.png)
![Rollout history](docs/images/rollout-history.png)

### Failed release test

I deployed an image tag that does not exist. The new Pod went into `ImagePullBackOff`, but the two old Pods kept serving traffic. One `kubectl rollout undo` restored the healthy state.

![Failed rollout](docs/images/failed-rollout.png)
![After the rollback](docs/images/rollback-fixed.png)

## What I learned and a problem I fixed

During my first rolling update, 2 of about 100 requests returned `502 Bad Gateway`. The ingress controller kept sending requests to a Pod for a short time after Kubernetes had started terminating it. I fixed it by adding a `preStop` hook (`sleep 5`) in `deployment.yaml`, which gives the ingress time to stop routing to the Pod before it shuts down. After that, the update ran with no failed requests.

## Troubleshooting notes

| Problem | Fix |
|---|---|
| `kubectl top pods` says "Metrics API not available" | Wait 1-2 minutes after enabling metrics-server |
| HPA shows `<unknown>` CPU | Metrics server not ready yet, or CPU `requests` missing in the Deployment |
| Pod in `ErrImagePull` | The image is not inside the cluster. Run `minikube image load <image>` |
| Docker Desktop shows an API or WSL error | Update Docker Desktop and run `wsl --update` |
| Ingress not reachable | Make sure `minikube tunnel` is running |
| PowerShell blocks venv activation | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |

## Clean up

```powershell
kubectl delete -f k8s/
minikube stop
```

The Secret in this repo is a dummy demo value. Never commit real credentials.