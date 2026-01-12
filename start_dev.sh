#!/bin/bash

# Define colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=== DeerFlow-Next Dev Startup ===${NC}"

# Check Python environment
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Start Backend
echo -e "${GREEN}[Backend] Starting Uvicorn on port 8000...${NC}"
export PYTHONPATH=$PYTHONPATH:$(pwd)
# Run in background
python deerflow_next/app/main.py > backend.log 2>&1 &
BACKEND_PID=$!

# Start Frontend
echo -e "${BLUE}[Frontend] Starting Next.js on port 3000...${NC}"
cd deerflow-web
npm run dev > frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

echo -e "${GREEN}=== Systems Running ===${NC}"
echo -e "Backend: http://localhost:8000/docs"
echo -e "Frontend: http://localhost:3000"
echo -e "Press Ctrl+C to stop both servers."

trap "kill $BACKEND_PID $FRONTEND_PID; exit" INT

wait $BACKEND_PID $FRONTEND_PID
