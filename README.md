⚡ FleetSentinel

FleetSentinel is a high-performance vehicle telemetry and fleet management ecosystem designed to monitor, analyze, and manage large fleets in real time.

It provides live vehicle telemetry, automated fault detection, intelligent maintenance workflows, and long-term analytics pipelines capable of handling fleets ranging from light scooters to heavy commercial trucks.

The platform simulates 100+ vehicles simultaneously, processes high-frequency telemetry streams, and visualizes the entire fleet through an interactive dashboard.

🚀 Key Features

🚗 Real-Time Telemetry Simulation

FleetSentinel includes a physics-based telemetry simulator capable of generating real-time data for 100+ vehicles.

Simulated parameters include:
	•	Speed
	•	Engine RPM
	•	Engine Temperature
	•	Fuel Consumption
	•	Vehicle Position
	•	Operational Status

This enables full-scale testing of telemetry systems without requiring physical vehicles.

⚠️ Automated Fault Detection

FleetSentinel includes a fault detection engine that continuously analyzes telemetry data to identify abnormal conditions.

Examples of monitored faults:
	•	High Engine Temperature
	•	Low Oil Pressure
	•	Brake System Failures
	•	Fuel System Anomalies

When detected, alerts are classified into:
	•	Critical Alerts
	•	Warning Alerts
	•	Informational Alerts

These alerts are processed instantly and sent to the maintenance pipeline.

🔐 Unified API Backend (FastAPI)

The backend is powered by FastAPI, providing a modern and high-performance API layer.

Features include:
	•	JWT-based authentication
	•	Telemetry ingestion endpoints
	•	Fleet data queries
	•	Alert processing
	•	Task scheduling
	•	Maintenance ticket generation

The API is designed to scale with high-frequency telemetry streams.

🛠 Smart Maintenance Bridge

FleetSentinel automatically converts critical alerts into maintenance tickets.

Each generated ticket contains:
	•	Fault type
	•	Vehicle ID
	•	Timestamp
	•	Recommended maintenance checklist
	•	Ticket status tracking

This ensures fault detection is immediately converted into actionable maintenance workflows.

📊 Multi-Tier Data Retention Pipeline

To efficiently manage large volumes of telemetry data, FleetSentinel implements a multi-level downsampling architecture.

Data is aggregated across multiple tiers:
Raw Telemetry → Minute Data → Hourly Data → Daily Data → Yearly Data

Benefits:
	•	Reduces database storage requirements
	•	Improves query performance
	•	Preserves long-term analytics capability

All aggregation processes run automatically in the background.

🖥 Fleet Dashboard (Streamlit)

FleetSentinel includes a high-density interactive dashboard built using Streamlit.

Dashboard capabilities:
	•	Live vehicle tracking
	•	Fleet health monitoring
	•	Maintenance ticket management
	•	Telemetry analytics
	•	Vehicle scheduling
	•	Interactive fleet maps

The dashboard allows fleet managers to monitor operations in real time.

🏗 System Architecture

FleetSentinel consists of multiple integrated components:
Telemetry Simulator
        │
        ▼
 FastAPI Backend (Telemetry Ingestion)
        │
        ▼
Fault Detection Engine
        │
        ▼
Alert → Maintenance Ticket Bridge
        │
        ▼
 MongoDB Storage
        │
        ▼
Downsampling Pipeline
        │
        ▼
Streamlit Fleet Dashboard

💻 Installation Guide

FleetSentinel can run on Windows, macOS, or Linux.

⸻

1️⃣ Prerequisites

Make sure the following software is installed:
	•	Python 3.9+
	•	MongoDB (Local installation or MongoDB Atlas)
	•	Git

Optional but recommended:
	•	Redis (for caching and background tasks)

2️⃣ Clone the Repository
git clone <your-repo-link>
cd FleetSentinel

3️⃣ Create Virtual Environment
python -m venv venv

4️⃣ Install Dependencies
pip install fastapi uvicorn streamlit pymongo redis bcrypt python-jose requests pandas streamlit-folium python-dotenv

⚙️ Configuration
Create a .env file in the project root directory.

MONGO_URI=mongodb://localhost:27017
DB_NAME=fleetsentinel
JWT_SECRET=your_super_secret_key_here

🗄 Database Initialization

Before running the system, initialize the database with default users, organizations, and maintenance rules.
python seed_db.py

🚦 Running the System

FleetSentinel runs as a multi-component system.

You need three terminals, each with the virtual environment activated.

⸻

Terminal 1 — Backend Server

Runs the FastAPI server.
python unified_server.py

Default API port:
http://localhost:8000

Terminal 2 — Telemetry Simulator

Starts the simulator that generates real-time telemetry data.
python simulator.py

This will simulate 100 vehicles sending telemetry continuously.

⸻

Terminal 3 — Fleet Dashboard

Launch the Streamlit dashboard.
streamlit run streamlit_app.py
Open the dashboard in your browser:
http://localhost:8501

📁 Project Structure
FleetSentinel
│
├── unified_server.py
│   FastAPI backend server and API endpoints
│
├── simulator.py
│   Physics-based vehicle telemetry generator
│
├── streamlit_app.py
│   Fleet monitoring dashboard
│
├── simulator_bridge.py
│   Fault detection and alert generation engine
│
├── downsampling.py
│   Multi-tier telemetry aggregation pipeline
│
├── seed_db.py
│   Database initialization script
│
├── db/
│   ├── database.py
│   │   MongoDB connection and helper utilities
│   │
│   └── alert_ticket_bridge.py
│       Converts alerts into maintenance tickets
│
└── .env

📈 Future Enhancements

Possible improvements for the platform:
	•	Kafka-based telemetry streaming
	•	Real GPS integration
	•	ML-based predictive maintenance
	•	Role-based fleet access control
	•	Docker deployment
	•	Kubernetes scaling

🛡 License

This project is licensed under the MIT License.

See the LICENSE file for more information.
