# Investment Fund

A microservice-based investment fund system built for the IEP course project (2026). Employees
create buy and sell orders, and directors approve or reject them. Votes can optionally go through
an Ethereum smart contract running on Ganache.

## Architecture

| Service            | Port | Stack                         | Responsibility                                           |
|--------------------|------|-------------------------------|----------------------------------------------------------|
| `auth_service`     | 5000 | Flask, SQLAlchemy, MySQL      | Registration, login (JWT), account deletion              |
| `employee_service` | 5001 | Flask, MongoDB, Redis         | Searching and creating buy/sell orders                   |
| `director_service` | 5002 | Flask, MongoDB, Redis, web3   | Reviewing pending orders, decisions, reports, on-chain voting |

Supporting infrastructure:

- **MySQL 8**: user accounts (`auth_db`)
- **MongoDB**: orders (`investment_fund`)
- **Redis**: shared state between the employee and director services
- **Ganache**: local Ethereum chain for the `OrderVote` contract

### Endpoints

| Service  | Method | Path                 |
|----------|--------|----------------------|
| auth     | POST   | `/register`          |
| auth     | POST   | `/login`             |
| auth     | POST   | `/delete`            |
| employee | POST   | `/search`            |
| employee | POST   | `/create_buy_order`  |
| employee | POST   | `/create_sell_order` |
| director | GET    | `/pending_orders`    |
| director | POST   | `/decision`          |
| director | GET    | `/report`            |

Every endpoint except `/register` and `/login` requires a JWT `Authorization: Bearer <token>`
header. The token carries the user's role (`employee` or `director`) in the `role` claim.

## Project layout

```
auth_service/        Authentication service
employee_service/    Employee-facing order service
director_service/    Director-facing review service
  contracts/         OrderVote.sol, compiled ABI/bytecode, and compile.sh
k8s/                 Kubernetes manifests (namespace: investment-fund)
tests/iep_grader/    pytest-based grader
docker-compose.yml   Local multi-container setup
```

## Running with Docker Compose

```bash
docker compose up -d --build
```

The services are then available at `http://localhost:5000` (auth), `:5001` (employee) and
`:5002` (director). Ganache listens on `:8545`.

To reset to a clean state (this deletes the database volumes):

```bash
docker compose down -v
docker compose up -d --build
```

## Running on Kubernetes

The manifests pull images from a local registry at `localhost:5000`.

```bash
# Start a local registry (once)
docker run -d --restart=always -p 5000:5000 --name local-registry registry:2

# Build, tag and push the images
for svc in auth employee director; do
  docker build -t localhost:5000/$svc-service:latest ./${svc}_service
  docker push localhost:5000/$svc-service:latest
done

# Deploy
kubectl apply -f k8s/
kubectl get pods -n investment-fund
kubectl get svc  -n investment-fund

# The auth service shares port 5000 with the registry, so forward it
kubectl port-forward -n investment-fund svc/auth-service 5000:5000
```

To reset:

```bash
kubectl delete namespace investment-fund
kubectl apply -f k8s/
```

See [`k8s/help.txt`](k8s/help.txt) for the full command list.

## Smart contract

`director_service/contracts/OrderVote.sol` implements approve/reject voting on an order. The
compiled ABI and bytecode are committed as `OrderVote.json`. After you edit the contract,
regenerate the JSON (this needs Docker) and rebuild the director service:

```bash
./director_service/contracts/compile.sh
```

## Configuration

Each service reads its settings from environment variables. `docker-compose.yml` and
`k8s/01-configmap.yaml` / `k8s/02-secret.yaml` set them. The main ones are:

| Variable                                  | Used by            | Purpose                           |
|-------------------------------------------|--------------------|-----------------------------------|
| `JWT_SECRET_KEY`                          | all                | Signs and verifies JWTs           |
| `DATABASE_URI`                            | auth               | MySQL connection string           |
| `WITH_AUTHENTICATION`                     | employee, director | Turns JWT checks on or off        |
| `ROLES_FIELD`, `EMPLOYEE_ROLE`, `DIRECTOR_ROLE` | employee, director | JWT role claim name and values |
| `MONGO_HOST`, `MONGO_PORT`, `MONGO_USERNAME`, `MONGO_PASSWORD`, `MONGO_DB_NAME` | employee, director | MongoDB connection |
| `REDIS_HOST`, `REDIS_PORT`                | employee, director | Redis connection                  |
| `BLOCKCHAIN_ENABLED`, `GANACHE_URL`       | director           | On-chain voting                   |

> The credentials in `docker-compose.yml` and `k8s/02-secret.yaml` are development defaults.
> Do not use them in a real deployment.

## Testing

The grader in `tests/iep_grader` runs the full business flow against the running services.

```bash
cd tests/iep_grader
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-pytest.txt

pytest -q --type all \
  --with-authentication --authentication-url http://127.0.0.1:5000 \
  --jwt-secret super-secret-key-change-in-production \
  --roles-field role --employee-role employee --director-role director \
  --employee-url http://127.0.0.1:5001 --director-url http://127.0.0.1:5002 \
  --with-blockchain --provider-url http://127.0.0.1:8545 \
  --wait-for-services --grade-report-file grade_report.json
```

See [`tests/iep_grader/README.md`](tests/iep_grader/README.md) for all grader options.
