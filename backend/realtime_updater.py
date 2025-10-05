"""
Real-time data updater service.
Continuously refreshes air quality data in the background.
"""
import time
import threading
from datetime import datetime, timedelta
from typing import Optional
import os


class RealtimeDataUpdater:
    """Background service that continuously updates air quality data."""
    
    def __init__(self, update_interval_seconds: int = 300, socketio=None):
        """
        Initialize the real-time updater.
        
        Args:
            update_interval_seconds: How often to update data (default: 5 minutes)
            socketio: SocketIO instance for broadcasting updates
        """
        self.update_interval = update_interval_seconds
        self.socketio = socketio
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.last_update: Optional[datetime] = None
        self.update_count = 0
        
    def start(self):
        """Start the background updater thread."""
        if self.running:
            print("Updater already running")
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._update_loop, daemon=True)
        self.thread.start()
        print(f"✓ Real-time updater started (interval: {self.update_interval}s)")
    
    def stop(self):
        """Stop the background updater."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        print("✓ Real-time updater stopped")
    
    def _update_loop(self):
        """Main update loop running in background thread."""
        from pipeline.ingest_tempo import ingest_tempo
        from pipeline.ingest_ground import ingest_ground
        from pipeline.fuse import fuse_observations
        from pipeline.utils import save_json
        from config import config
        
        print("Real-time update loop started...")
        
        while self.running:
            try:
                print(f"\n[{datetime.utcnow().isoformat()}] Running real-time update #{self.update_count + 1}...")
                
                # Default center (can be made dynamic based on user locations)
                center = (37.7749, -122.4194)  # San Francisco
                
                # Ingest latest data (last 6 hours)
                tempo_data = ingest_tempo(
                    center=center,
                    hours=6,
                    use_real_api=False  # Use mock in demo mode
                )
                
                ground_data = ingest_ground(
                    center=center,
                    n_stations=10,
                    hours=6,
                    use_real_api=False
                )
                
                # Fuse observations
                fused_data = fuse_observations(
                    tempo_data, 
                    ground_data, 
                    radius_km=config.FUSION_RADIUS_KM
                )
                
                # Save to latest.json
                output_path = os.path.join(config.DATA_DIR, 'latest.json')
                save_json(fused_data, output_path)
                
                self.last_update = datetime.utcnow()
                self.update_count += 1
                
                print(f"✓ Update complete: {len(fused_data['observations'])} observations")
                
                # Broadcast update via WebSocket if available
                if self.socketio:
                    # Send summary to all connected clients
                    self.socketio.emit('data_update', {
                        'status': 'updated',
                        'timestamp': self.last_update.isoformat(),
                        'observation_count': len(fused_data['observations']),
                        'update_number': self.update_count
                    })
                    print("✓ Broadcasted update to connected clients")
                
            except Exception as e:
                print(f"Error in update loop: {e}")
                import traceback
                traceback.print_exc()
            
            # Wait for next update
            print(f"Next update in {self.update_interval} seconds...")
            time.sleep(self.update_interval)
    
    def get_status(self) -> dict:
        """Get current updater status."""
        return {
            'running': self.running,
            'update_interval_seconds': self.update_interval,
            'last_update': self.last_update.isoformat() if self.last_update else None,
            'update_count': self.update_count,
            'next_update_in_seconds': self.update_interval if self.running else None
        }
