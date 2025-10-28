"""
CSV Handler - Utilities for loading and saving CSV files.
"""
import csv
from typing import Dict, Optional, Any


class CSVHandler:
    """
    Handles CSV file operations for SmartHub data.
    """
    
    @staticmethod
    def load_csv(filename: str) -> Optional[Dict]:
        """
        Load CSV file into dictionary format.
        
        :param filename: CSV file to load
        :return: Data dictionary or None if failed
        """
        try:
            data = {}
            
            with open(filename, 'r') as csvfile:
                reader = csv.reader(csvfile)
                headers = next(reader)
                
                # Initialize data dictionary
                for header in headers:
                    data[header] = []
                
                # Read rows and convert values
                for row in reader:
                    for header, value in zip(headers, row):
                        data[header].append(CSVHandler._convert_value(value))
            
            # Convert single-element lists to scalar
            for key, value in data.items():
                if len(value) > 1 and value[1] == '':
                    data[key] = value[0]
            
            return data
            
        except Exception as e:
            print(f"Error loading CSV: {e}")
            return None
    
    @staticmethod
    def export_raw_data(data: Dict, filename: str) -> bool:
        """
        Export raw data to CSV.
        
        :param data: Data to export
        :param filename: Output filename
        :return: True if successful
        """
        try:
            # Find max length
            max_length = max(
                len(v) if isinstance(v, list) else 1
                for v in data.values()
            )
            
            # Convert to lists and pad
            listed_data = {
                key: [value] if not isinstance(value, list) else value
                for key, value in data.items()
            }
            
            output_data = {
                key: value + [None] * (max_length - len(value))
                for key, value in listed_data.items()
            }
            
            # Write CSV
            with open(filename, 'w', newline='') as csvfile:
                fieldnames = output_data.keys()
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for i in range(max_length):
                    row = {key: output_data[key][i] for key in fieldnames}
                    writer.writerow(row)
            
            return True
            
        except Exception as e:
            print(f"Error exporting raw data: {e}")
            return False
    
    @staticmethod
    def _convert_value(value: str) -> Any:
        """
        Convert string value to appropriate type.
        
        :param value: String value
        :return: Converted value (int, float, or str)
        """
        try:
            if '.' in value:
                return float(value)
            else:
                return int(value)
        except ValueError:
            return value
