"""
Metrics Calculator - Calculates and exports bout metrics from SmartHub data.
"""
from typing import Dict, Optional
import pandas as pd

from base_ble.data_analyze import calculate_bout, export_metrics


class MetricsCalculator:
    """
    Calculates bout metrics and exports data.
    """
    
    @staticmethod
    def export_metrics_to_csv(data: Dict, filename: str) -> bool:
        """
        Calculate metrics and export to CSV.
        
        :param data: Test run data
        :param filename: Output CSV filename
        :return: True if successful
        """
        try:
            # Calculate metrics
            metrics = calculate_bout(
                time=data['elapsed_time_s'],
                distance=data['distance_m'],
                velocity=data['velocity']
            )
            
            # Export to DataFrame
            output_data = export_metrics(
                time_from_start=data['elapsed_time_s'],
                distance=data['distance_m'],
                velocity=data['velocity'],
                heading=data['heading_deg'],
                trajectory_x=data['traj_x'],
                trajectory_y=data['traj_y'],
                metrics=metrics
            )
            
            # Save to CSV
            output_data.to_csv(filename, index=False)
            return True
            
        except Exception as e:
            print(f"Error exporting metrics: {e}")
            return False
