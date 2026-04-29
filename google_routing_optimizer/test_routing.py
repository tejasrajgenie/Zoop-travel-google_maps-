from datetime import datetime
from router import build_multi_stop_route
from map_renderer import draw_route_on_map
import pprint

def test_api_key_and_routing():
    # Example Coordinates somewhere in Riyadh, Saudi Arabia
    # Point 1 (Start)
    start_pt = (24.7136, 46.6753)
    # Point 2 (Middle)
    middle_pt = (24.7230, 46.6800)
    # Point 3 (Destination)
    end_pt = (24.7300, 46.6900)
    
    waypoints = [start_pt, middle_pt, end_pt]
    
    # Pre-defined durations at stops (in seconds)
    # E.g., we wait 10 minutes (600 seconds) at the middle point
    stop_durations = [600] 
    
    # We set initial departure time to now
    start_time = datetime.now()

    try:
        print("Sending transit routing requests to Google Maps API...")
        print("Please wait as we stitch the multi-stop transit nodes together...")
        
        result = build_multi_stop_route(
            waypoints=waypoints, 
            start_departure_time=start_time, 
            stop_durations_seconds=stop_durations
        )
        
        print("\n=== ROUTING SUCCESSFUL ===")
        print(f"Total Distance: {result['total_distance_meters']} meters")
        print(f"Total Duration: {result['total_duration_seconds']} seconds")
        print(f"Number of maneuver Steps: {len(result['steps'])}")
        
        print("\nFirst 3 navigation steps:")
        pprint.pprint(result['steps'][:3])
        
        # Now render everything to map
        draw_route_on_map(
            geometry=result["geometry"],
            steps=result["steps"],
            waypoints=waypoints,
            output_filename="transit_map.html"
        )
        
    except Exception as e:
        print("\n=== API CALL FAILED ===")
        print(f"Error Details: {e}")
        print("\nThis usually means one of two things:")
        print("1. Your API Key is invalid or not pasted into config.py")
        print("2. The 'Directions API' is not enabled on your Google Cloud Console for this key.")

if __name__ == "__main__":
    test_api_key_and_routing()
