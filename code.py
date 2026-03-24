# Importing board and os libraries
import board
import os

# Importing display libraries
import adafruit_display_text.label
import displayio
import framebufferio
import rgbmatrix

#Importing WiFi and connection libraries
import adafruit_connection_manager
import wifi

# Importing HTTP request library
import adafruit_requests

# Time stuff
import adafruit_datetime
import time

# Release any displays that may be currently in use
displayio.release_displays()

# The display pins
matrix = rgbmatrix.RGBMatrix(
    width=64,
    height=32,
    bit_depth=1,
    rgb_pins=[
        board.IO1,
        board.IO2,
        board.IO3,
        board.IO5,
        board.IO4,
        board.IO6,
    ],
    addr_pins=[
        board.IO8,
        board.IO7,
        board.IO10,
        board.IO9,
    ],
    clock_pin=board.IO12,
    latch_pin=board.IO11,
    output_enable_pin=board.IO13,
)

# Shit's got COLORS. IMAGINE THAT!
brightnessMultiplier = 0xFF
red = (0x00 * brightnessMultiplier) << 16
green = (0x00 * brightnessMultiplier) << 8
blue = 0x00 * brightnessMultiplier
color = (red | green | blue)

# Wait, there's a DISPLAY here? Who would've guessed?
display = framebufferio.FramebufferDisplay(matrix, auto_refresh=False)

# Set up WiFi Details
ssid = os.getenv("HOTSPOT_SSID")
password = os.getenv("HOTSPOT_PASSWORD")

# Initialize connection
pool = adafruit_connection_manager.get_radio_socketpool(wifi.radio)
ssl_context = adafruit_connection_manager.get_radio_ssl_context(wifi.radio)
requests = adafruit_requests.Session(pool, ssl_context)

API_KEY = os.getenv("API_KEY")
GET_URL = "https://api-v3.mbta.com"
ROUTE_NAME = "CR-Fitchburg"
STOP_NAME = "place-FR-0253"

def connect():
    print(f"Connecting to WiFi SSID: {ssid}")

    try:
        wifi.radio.connect(ssid, password)
    except OSError as e:
        print(f"Could not connect to WiFi: {e}")
        return False
    print("Connected to WiFi!")
    return True

def apiRequest(direction, limit, type="prediction"):
    requestWithParams = GET_URL + f"/{type + 's'}?filter[route]={ROUTE_NAME}&filter[stop]={STOP_NAME}&filter[direction_id]={direction}&sort=departure_time&include=trip&fields[prediction]=departure_time&fields[trip]=headsign,name&page[limit]={limit}"
    # print("requestWithParams: ", requestWithParams)
    return requests.get(requestWithParams, headers={"x-api-key": API_KEY})

def getTrainTimes(limit=2):
    # Holder for the overall result dictionary, with predictions for both directions
    resultData = {}

    for direction in [0, 1]:
        # List to hold predictions for each direction
        directionPredictions = []

        response = apiRequest(direction, limit,)
        # print("response status code: ", response.status_code)

        if response.status_code == 200:
            data = response.json()
            # print("response data: ", data)

            # JSON data for predictions, if there are any
            predictionData = data.get("data", [])
            predictionIncludedData = data.get("included", [])

            # List to hold trips we have already handled
            handledTrips = []

            for i in range(0, limit):
                if i < len(predictionData):
                    print("realtime prediction found for direction: ", direction, " and index: ", i)
                    prediction = predictionData[i]
                    included = next((item for item in predictionIncludedData if item["id"] == prediction["relationships"]["trip"]["data"]["id"]))

                    # Dictionary for the current prediction
                    predictionInfo = {
                        "departure_time": prediction["attributes"]["departure_time"],
                        "headsign": included["attributes"]["headsign"] if included else "Unknown"
                    }
                    
                    # print("prediction: ", prediction)
                    directionPredictions.append(predictionInfo)
                    handledTrips.append(prediction["relationships"]["trip"]["data"]["id"])
                    # print("handledTrips: ", handledTrips)
                else:
                    print("using schedule data for direction ", direction, " and index ", i)
                    # i + 1 because I starts at 0, not one, and we need one more schedule element than the number of predictions
                    response = apiRequest(direction, i+1, "schedule")
                    if response.status_code == 200:
                        data = response.json()
                        # print("schedule response data: ", data)

                        # JSON data for schedules, if there are any
                        scheduleData = data.get("data", [])
                        scheduleIncludedData = data.get("included", [])                 

                        for j in range (0, i+1):
                            if j < len(scheduleData):
                                schedule = scheduleData[j]
                                included = next((item for item in scheduleIncludedData if item["id"] == schedule["relationships"]["trip"]["data"]["id"]))
                                if schedule["relationships"]["trip"]["data"]["id"] not in handledTrips:
                                    scheduleInfo= {
                                        "departure_time": schedule["attributes"]["departure_time"],
                                        "headsign": included["attributes"]["headsign"] if included else "Unknown"
                                    }
                                    # print("scheduleInfo: ", scheduleInfo)
                                    directionPredictions.append(scheduleInfo)
                                    handledTrips.append(schedule["relationships"]["trip"]["data"]["id"])
                                    # print("handledTrips: ", handledTrips)
                                    break
                            else:
                                # If we have no more schedules, add a placeholder prediction
                                prediction = None
                                directionPredictions.append(prediction)
                                break
        resultData[f"direction{direction}"] = directionPredictions
    return resultData


while connect():
    trainTimes = getTrainTimes()
    print(trainTimes)
    time.sleep(60)