#!/bin/bash
# Package the project for NASA Space Apps submission

set -e

PACKAGE_NAME="airflow-nasa-space-apps-$(date +%Y%m%d)"
OUTPUT_FILE="${PACKAGE_NAME}.zip"

echo "========================================="
echo "Packaging AirFlow for Submission"
echo "========================================="

# Clean up temporary files
echo "Cleaning temporary files..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true
find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true

# Create temporary directory
TEMP_DIR=$(mktemp -d)
PACKAGE_DIR="$TEMP_DIR/$PACKAGE_NAME"
mkdir -p "$PACKAGE_DIR"

echo "Copying files to $PACKAGE_DIR..."

# Copy project files
cp -r backend frontend tests scripts .github "$PACKAGE_DIR/"
cp README.md LICENSE .gitignore .env.example requirements.txt Dockerfile Makefile "$PACKAGE_DIR/" 2>/dev/null || true
cp pitch.md 2_minute_pitch.txt TODO_REAL_API.md demo_payload.json "$PACKAGE_DIR/" 2>/dev/null || true

# Create demo-recording-steps.txt if exists
if [ -f "demo-recording-steps.txt" ]; then
    cp demo-recording-steps.txt "$PACKAGE_DIR/"
fi

# Create notebooks directory if it exists
if [ -d "notebooks" ]; then
    cp -r notebooks "$PACKAGE_DIR/"
fi

# Create zip file
echo "Creating zip archive..."
cd "$TEMP_DIR"
zip -r "$OUTPUT_FILE" "$PACKAGE_NAME" -q

# Move to project root
mv "$OUTPUT_FILE" "$OLDPWD/"

# Clean up
rm -rf "$TEMP_DIR"

echo ""
echo "========================================="
echo "Package created successfully!"
echo "========================================="
echo ""
echo "Output file: $OUTPUT_FILE"
echo "Size: $(du -h "$OUTPUT_FILE" | cut -f1)"
echo ""
echo "Ready for submission to NASA Space Apps Challenge!"
echo "========================================="
