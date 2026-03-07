*FleetSentinel* ⚡
FleetSentinel is a high-performance vehicle telemetry and fleet management ecosystem. It provides real-time monitoring, automated fault detection, multi-stage data aggregation, and a complete maintenance lifecycle management system for diverse vehicle fleets (Scooters to Heavy Trucks).

🚀 *Core Features*
Real-time Telemetry Simulator: Simulates a fleet of 100+ vehicles with physics-based modeling for speed, RPM, temperature, and fuel consumption.

Automated Fault Detection: A dedicated bridge that runs complex detectors (Engine Temp, Oil Pressure, Air Brakes, etc.) to fire critical/warning alerts.

Unified API (FastAPI): A robust backend managing JWT-based authentication, telemetry ingestion, and task scheduling.

Smart Maintenance Bridge: Automatically converts critical vehicle faults into actionable maintenance tickets with pre-defined checklists.

Multi-Tier Data Retention: A 4-level downsampling pipeline (Raw → Minute → Hourly → Daily → Yearly) to optimize MongoDB storage.

Fleet Dashboard (Streamlit): A futuristic, high-density UI featuring live maps, health metrics, ticket management, and vehicle scheduling.

💻 *Setup & Installation (Any Device)*
Whether you are on Windows, macOS, or Linux, follow these steps to get the environment ready.

1. Prerequisites
Python 3.9+ installed.

MongoDB installed and running (Local or Atlas).

Git (to clone the project).

2. Environment Setup
Open your terminal and run:

Bash
# Clone the repository
git clone <your-repo-link>
cd FleetSentinel

# Create and activate virtual environment
python -m venv venv

# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install fastapi uvicorn streamlit pymongo redis bcrypt python-jose requests pandas streamlit-folium python-dotenv
3. Configuration
Create a .env file in the root directory:

Code snippet
MONGO_URI=mongodb://localhost:27017
DB_NAME=fleetsentinel
JWT_SECRET=your_super_secret_key_here
4. Database Seeding
Initialize the users, organizations, and maintenance rules:

Bash
python seed_db.py
🚦 Running the System
To see the full ecosystem in action, you must open three separate terminal windows (with your virtual environment activated in each):

Terminal 1: The Backend (API)
This handles all data processing and security.

Bash
python unified_server.py
Terminal 2: The Simulator (Data)
This generates live telemetry for 100 vehicles and sends it to the server.

Bash
python simulator.py
Terminal 3: The Dashboard (UI)
The visual interface to monitor the fleet.

Bash
streamlit run streamlit_app.py
📁 Project Structure
unified_server.py: Core FastAPI application and API endpoints.

simulator.py: Physics-based vehicle telemetry generator.

streamlit_app.py: High-density Fleet Management Dashboard.

downsampling.py: Data aggregation pipeline (Raw to Yearly).

db/database.py: MongoDB connection and helper logic.

db/alert_ticket_bridge.py: Automated logic for turning alerts into tickets.

simulator_bridge.py: The fault detection engine.

🌐 *Platform Specifics*
Windows: Recommended to use PowerShell. If python is not recognized, try py.

macOS/Linux: Ensure you use python3 and pip3 if the system default is Python 2.7.

Headless/Server: If running on a VPS, ensure ports 8000 (API) and 8501 (Dashboard) are open in your firewall.

🛡️ *License*
Distributed under the MIT License. See LICENSE for details.
