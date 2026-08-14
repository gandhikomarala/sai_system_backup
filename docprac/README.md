# 🐳 DockDash: Simple Docker Sandbox

Welcome to **DockDash**! This is a simple, highly-polished web application built from scratch to demonstrate and experiment with core Docker concepts: **containerization**, **port forwarding**, **environment variables**, and **data persistence**.

The application is written in **Python (Flask)** with a premium glassmorphic frontend dashboard. It displays system/container attributes in real-time and hosts a persistent tasks log.

---

## 🛠️ Docker Concepts Demonstrated

1. **Port Binding (`ports`)**
   - The Flask application runs on port `5000` inside the container.
   - Using port mapping (`5000:5000` in `docker-compose.yml`), Docker routes incoming host computer traffic directly to Flask inside the container.

2. **Environment Variable Injection (`environment`)**
   - You can dynamically customize the application without rebuilding the image!
   - Modify the `DASHBOARD_TITLE` and `APP_ENV` keys in `docker-compose.yml` to see changes update dynamically on the page.

3. **Data Persistence (`volumes`)**
   - Typically, container filesystems are ephemeral—when a container is deleted, its data is lost.
   - We mount a persistent volume (`dash-data` mapped to `/app/data`). Tasks are saved in `/app/data/tasks.json` on this volume.
   - Even if you run `docker compose down` (destroying the container), the tasks will persist and reload when you start the container again.

4. **Security Isolation (`USER`)**
   - The container runs under a non-root system user (`appuser` with UID `10001`). This limits potential security breaches by preventing root-level access to the container filesystem.

---

## 🚀 Quick Start Guide

### Prerequisites
Make sure you have [Docker](https://www.docker.com/products/docker-desktop/) installed and running on your system.

### 1. Build and Run the Container
Open your terminal in this directory and execute:
```bash
docker compose up --build -d
```
* **`--build`**: Compiles the Dockerfile into a fresh image.
* **`-d`**: Runs the container in the background (detached mode).

### 2. View the App
Open your web browser and navigate to:
```text
http://localhost:5000
```

### 3. Verify Persistence (The Volume Test)
1. Add 2 or 3 tasks on the webpage.
2. In your terminal, destroy the active container:
   ```bash
   docker compose down
   ```
3. Restart the container:
   ```bash
   docker compose up -d
   ```
4. Refresh your browser at `http://localhost:5000`. Notice your tasks are **still there**!

### 4. Verify Environment Customization
1. Open [docker-compose.yml](file:///c:/Users/balas/Downloads/docprac/docker-compose.yml) in your editor.
2. Change the `DASHBOARD_TITLE` line to:
   ```yaml
   - DASHBOARD_TITLE=My Custom Sandbox Dashboard
   ```
3. Apply the changes instantly:
   ```bash
   docker compose up -d
   ```
4. Refresh the webpage to see the updated title!

---

## ⚙️ Reference Commands Cheat Sheet

| Action | Command | Description |
| :--- | :--- | :--- |
| **Start Services** | `docker compose up -d` | Starts containers in background |
| **Rebuild & Start** | `docker compose up --build -d` | Builds changes to Dockerfile/code and starts |
| **Check Logs** | `docker compose logs -f` | Follow stdout/stderr logs from the application |
| **Stop & Clean** | `docker compose down` | Safely stops containers and clears network |
| **Destroy Everything** | `docker compose down -v` | Stops containers and **deletes persistent volumes** (resets tasks) |
| **Container Terminal** | `docker exec -it dockdash_app /bin/bash` | Connects a bash terminal directly inside the container |
