"""
Database Manager - Handles all MongoDB operations for SmartHub test data.
"""
from typing import Dict, List, Optional
from pymongo import MongoClient

from utils.calc import get_velocity_m_s, get_heading_deg


class DatabaseManager:
    """
    Manages database operations for SmartHub test data.
    
    Provides clean interface for CRUD operations on test runs.
    """
    
    def __init__(self, database: MongoClient):
        """
        Initialize database manager.
        
        :param database: MongoDB client
        """
        self.test_collection = database.Smarthub.test_collection if database else None
    
    def get_test_runs_by_user(self, user_id: str) -> List[Dict]:
        """
        Get all test runs for a user.
        
        :param user_id: User ID to search for
        :return: List of test run documents
        """
        if not self.test_collection:
            return []
        
        return list(self.test_collection.find(
            {'user_id': user_id},
            {'_id': 1, 'test_name': 1}
        ))
    
    def get_test_run(self, test_id: str) -> Optional[Dict]:
        """
        Get a specific test run.
        
        :param test_id: Test run ID
        :return: Test run data or None if not found
        """
        if not self.test_collection:
            return None
        
        results = list(self.test_collection.find({'_id': test_id}))
        return results[0] if results else None
    
    def update_test_metadata(self, test_id: str, metadata: Dict) -> bool:
        """
        Update metadata for a test run.
        
        :param test_id: Test run ID
        :param metadata: Metadata fields to update
        :return: True if successful
        """
        if not self.test_collection:
            return False
        
        result = self.test_collection.update_one(
            {'_id': test_id},
            {'$set': metadata}
        )
        
        return result.modified_count > 0 or result.matched_count > 0
    
    def delete_test_run(self, test_id: str) -> bool:
        """
        Delete a test run.
        
        :param test_id: Test run ID
        :return: True if successful
        """
        if not self.test_collection:
            return False
        
        result = self.test_collection.delete_one({'_id': test_id})
        return result.deleted_count > 0
    
    @staticmethod
    def normalize_data_lengths(data: Dict) -> Dict:
        """
        Ensure all data arrays have consistent length.
        
        Uses trajectory length as reference and truncates longer arrays.
        
        :param data: Test run data
        :return: Normalized data
        """
        if 'traj_x' not in data:
            return data
        
        min_len = len(data['traj_x'])
        
        for key, value in data.items():
            if isinstance(value, list) and len(value) > min_len:
                data[key] = value[:min_len]
        
        return data
    
    @staticmethod
    def ensure_calculated_fields(data: Dict) -> Dict:
        """
        Ensure calculated fields exist (for legacy data).
        
        :param data: Test run data
        :return: Data with calculated fields
        """
        if 'heading_deg' not in data:
            data['heading_deg'] = get_heading_deg(
                data['elapsed_time_s'],
                data['gyro_left_smoothed'],
                data['gyro_right_smoothed']
            )
        
        if 'velocity' not in data:
            data['velocity'] = get_velocity_m_s(
                data['elapsed_time_s'],
                data['gyro_left_smoothed'],
                data['gyro_right_smoothed']
            )
        
        return data
