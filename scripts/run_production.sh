#!/bin/bash
# Convenience wrapper to run the production system from root directory
# This script forwards all arguments to the main startup script

exec ./main_production_system/start_production.sh "$@"