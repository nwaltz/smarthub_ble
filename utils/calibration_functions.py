import numpy as np
from scipy.spatial import cKDTree
from utils.calc import get_displacement_m, get_velocity_m_s, get_top_traj, get_heading_deg


def minimize_turnaround(params, test):
    """
    Optimizes calibration parameters by minimizing trajectory errors during a turnaround test.
    
    This function analyzes a robot's trajectory during a turnaround maneuver and computes
    multiple loss metrics to evaluate how well the calibration parameters match the expected
    behavior (straight line out, turn around, straight line back).
    
    Args:
        params: Tuple of (ml, mr, W) calibration parameters
                - ml: left wheel multiplier
                - mr: right wheel multiplier
                - W: distance between wheels
        test: Dictionary containing test data with keys:
              - 'elapsed_time_s' or 'time_from_start': time array
              - 'gyro_left_smoothed': smoothed left gyro readings
              - 'gyro_right_smoothed': smoothed right gyro readings
    
    Returns:
        tuple: (net_loss, net_distance_error, turn_loss)
               - net_loss: RMS distance between forward and return trajectories
               - net_distance_error: deviation from expected 10m total distance
               - turn_loss: average deviation from ideal straight lines
    """
    ml, mr, W = params

    if 'elapsed_time_s' in test:
        time_from_start = np.array(test['elapsed_time_s'])
    elif 'time_from_start' in test:
        time_from_start = np.array(test['time_from_start'])
    else:
        raise ValueError("No time data found")
    
    min_len = min(len(time_from_start), len(test['gyro_left_smoothed']), len(test['gyro_right_smoothed']))

    # Truncate all arrays to the minimum length
    time_from_start = time_from_start[:min_len]
    rot_l = np.array(test['gyro_left_smoothed'])[:min_len]
    rot_r = np.array(test['gyro_right_smoothed'])[:min_len]

    # Calculate motion metrics using calibrated gyro values (multiplied by ml/mr)
    disp_m = np.array(get_displacement_m(time_from_start, rot_l*ml, rot_r*mr, dist_wheels=W, diameter=1))
    heading = np.array(get_heading_deg(time_from_start, rot_l*ml, rot_r*mr, dist_wheels=W, diameter=1))
    velocity = np.array(get_velocity_m_s(time_from_start, rot_l*ml, rot_r*mr, dist_wheels=W, diameter=1))
    # Get 2D trajectory (x, y positions over time)
    traj = np.array(get_top_traj(disp_m, velocity, heading, time_from_start, dist_wheels=W, diameter=1))

    # Identify the start and end of the turnaround by detecting large heading changes
    # Use function attributes to cache these values across optimization iterations
    if not hasattr(minimize_turnaround, "start_turn"):
        # Calculate rate of change in heading
        heading_diff = [0]
        for i in range(1, len(heading)):
            heading_diff.append(heading[i] - heading[i-1])

        # Find points where heading changes significantly (> 0.1 deg per sample)
        turning_points = np.where(np.abs(np.array(heading_diff)) > 0.1)
        if turning_points:
            # Find the largest consecutive group of turning points (the actual turn)
            minimize_turnaround.start_turn, minimize_turnaround.end_turn = (largest_consecutive_group(turning_points[0])[0], largest_consecutive_group(turning_points[0])[-1])
            print(time_from_start[minimize_turnaround.start_turn], time_from_start[minimize_turnaround.end_turn])

    start_turn = minimize_turnaround.start_turn
    end_turn = minimize_turnaround.end_turn

    # Debug: print the distance traveled during straight segments (should sum to ~10m)
    print(10 - (disp_m[start_turn] + (disp_m[-1] - disp_m[end_turn])))

    # Calculate error in total distance traveled (expected: 10m)
    net_distance_error = (10 - disp_m[-1])

    # Split trajectory into before-turn and after-turn segments
    first_half = traj[:start_turn]
    second_half = traj[end_turn:]

    # Create ideal straight-line trajectories for comparison
    straight_line_start = np.linspace(np.array([0,0]), np.array(first_half[-1]), 3000)
    straight_line_end = np.linspace(np.array(second_half[0]), np.array([0,0]), 3000)

    # Compute how much each trajectory segment deviates from a straight line
    turn_loss = (compute_net_loss(first_half, straight_line_start) + compute_net_loss(second_half, straight_line_end)) / 2

    # Compute how well the return path matches the forward path (symmetry check)
    net_loss = compute_net_loss(first_half, second_half)

    return net_loss, net_distance_error, turn_loss

def largest_consecutive_group(nums, min_size=60, threshold=0.5):
    """
    Finds the largest consecutive group of indices in an array.
    
    Used to identify the actual turnaround maneuver from scattered turning points
    by finding the longest sequence of consecutive indices.
    
    Args:
        nums: Array of indices where turning was detected
        min_size: Minimum number of consecutive points to consider a valid group (default: 60)
        threshold: Minimum value threshold for points in the group (default: 0.5)
    
    Returns:
        list: All indices that are part of valid consecutive groups meeting the criteria
    """
    groups, current = [], [nums[0]]

    # Build consecutive groups
    for i in range(1, len(nums)):
        if nums[i] == nums[i - 1] + 1:
            # Continue current consecutive group
            current.append(nums[i])
        else:
            # End of consecutive group - check if it meets criteria
            if len(current) > min_size and any(x > threshold for x in current):
                groups.extend(current)
            current = [nums[i]]

    # Don't forget to check the last group
    if len(current) > min_size and any(x > threshold for x in current):
        groups.extend(current)

    return groups

def compute_net_loss(points1, points2):
    """
    Computes the RMS (root mean square) distance between two sets of points.
    
    For each point in points1, finds the closest point in points2 and calculates
    the distance. Returns the RMS of all these distances as a measure of how well
    the two trajectories match.
    
    Args:
        points1: Array of (x, y) tuples representing the first set of points
        points2: Array of (x, y) tuples representing the second set of points
    
    Returns:
        float: RMS distance between the two point sets
    """
    # Convert lists to numpy arrays for efficient computation
    points1 = np.array(points1)
    points2 = np.array(points2)

    # Build KDTree for efficient nearest-neighbor search in O(log n) time
    tree = cKDTree(points2)

    # Find nearest neighbor distances for all points in points1
    distances, _ = tree.query(points1)

    # Calculate root mean square distance as the loss metric
    rms_distance = np.sqrt(np.mean(distances ** 2))

    return rms_distance