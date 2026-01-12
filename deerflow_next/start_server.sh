#!/bin/bash

# Define colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== DeerFlow Next All-in-One Launcher ===${NC}"

# 1. Cleanup Ports
echo -e "${RED}[Cleanup] Killing existing processes on ports 8000 & 3000...${NC}"
lsof -ti:8000 | xargs kill -9 2>/dev/null
lsof -ti:3000 | xargs kill -9 2>/dev/null
sleep 1

# 2. Start Backend
echo -e "${GREEN}[Backend] Starting API Server...${NC}"
# Ensure we are in the project root context for imports
export PYTHONPATH=$PYTHONPATH:$(pwd)/..
# Run in background
uvicorn deerflow_next.app.main:app --host 0.0.0.0 --port 8000 --reload > backend.log 2>&1 &
BACKEND_PID=$!
echo -e "${GREEN}[Backend] PID: $BACKEND_PID (Logging to backend.log)${NC}"

# 3. Start Frontend
echo -e "${BLUE}[Frontend] Starting Web Dashboard...${NC}"
cd ../deerflow-web
npm run dev > frontend.log 2>&1 &
FRONTEND_PID=$!
echo -e "${BLUE}[Frontend] PID: $FRONTEND_PID (Logging to frontend.log)${NC}"

# 4. Wait
echo -e "${GREEN}✅ System is running! Access at http://localhost:3000${NC}"
echo -e "Press Ctrl+C to stop both servers."

trap "kill $BACKEND_PID $FRONTEND_PID; exit" INT

wait $BACKEND_PID $FRONTEND_PID
