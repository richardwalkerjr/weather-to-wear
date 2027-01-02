import requests
import json
from datetime import date
from ollama import chat

#AGENT VARIABLES
MODEL = "openchat:7b"
MODEL_URL = "http://localhost:11434/api/chat"

#GLOBAL VARIABLES
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
METEO_URL = "https://api.open-meteo.com/v1/forecast"
WMO_CODES = {
    "0": "Clear sky",
    "1": "Mainly clear",
    "2": "Partly cloudy",
    "3": "Overcast",
    "45": "Fog",
    "48": "Depositing rime fog",
    "51": "Light drizzle",
    "53": "Moderate drizzle",
    "55": "Dense drizzle",
    "56": "Light freezing drizzle",
    "57": "Dense freezing drizzle",
    "61": "Slight rain",
    "63": "Moderate rain",
    "65": "Heavy rain",
    "66": "Light freezing rain",
    "67": 'Heavy freezing rain',
    "71": "Slight snowfall",
    "73": "Moderate snowfall",
    "75": "Heavy snowfall",
    "77": "Snow grains",
    "80": "Slight rain showers",
    "81": "Moderate rain showers",
    "82": "Violent rain showers",
    "85": "Slight snow showers",
    "86": "Heavy snow showers",
    "95": "Thunderstorm",
    "96": "Thunderstorm with slight hail *",
    "97": "Heavy thunderstorm",
    "99": "Thunderstorm with heavy hail *"
}

WMO_CONDITIONS = {
    "evnet_location": ["indoors", "outdoors"],
    "event_activity": ["physical", "nonphysical"]
}

TRIP_SCHEMA = {
    "type": "object",
    "properties": {
        "city": {"type": "string"},
        "state": {"type": "string"},
        "start_date": {"type": "string"},
        "end_date": {"type": "string"},
    },
    "required": ["city", "state", "start_date", "end_date"],
}

# OUTPUT_SCHEMA = {}


def get_location(city, state):
    '''Get location (city, state) from the provided prompt and acquire the geolocation'''
    params = {"name": f"{city}, {state}", "count": "5", "format": "json", "language": "en"}
    response = requests.get(GEOCODING_URL, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    for i in data.get("results", []):
        if i.get("admin1", "").lower() == state.lower():
            return i
    return None

def get_weather(latitude, longitude, start_date, end_date):
    '''Use the lat and long provided from get_location() to provide weather data for the location'''
    params = {
        "latitude": latitude, 
        "longitude": longitude, 
        "timezone": "auto",
        "daily": ["temperature_2m_max", "temperature_2m_min", "weather_code"],
        #"hourly": ["temperature_2m", "weather_code"],
        #"current": ["temperature_2m", "weather_code"],
	    "wind_speed_unit": "mph",
	    "temperature_unit": "fahrenheit",
	    "precipitation_unit": "inch",
	    "start_date": start_date,
	    "end_date": end_date
        }
    response = requests.get(METEO_URL, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()
    return data

TOOLS = { "get_location": get_location, "get_weather": get_weather}

def ask_model(system_prompt, user_prompt, schema=None) :
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    response = chat(model=MODEL, messages=messages, format=schema, stream=False)
    return(response['message']['content'])

def main():
    question = input("Provide some details about your trip: ")

    action_prompt = (
        f"Today is {date.today():%A, %Y-%m-%d}. Extract the trip details as JSON. "
        "Use full state names and YYYY-MM-DD dates. If no dates are given, use today. "
        "If the city or state is not mentioned, use an empty string. Do not guess."
        "If end_date extends past last day of calendar year, increase the year by +1"
        "Use OUTPUT_SCHEMA as the format to formulate your responses"
    )

    trip = json.loads(ask_model(action_prompt, question, TRIP_SCHEMA))
    #print(trip)  # check what the model extracted

    city = trip["city"] or input("Which city? ")
    state = trip["state"] or input("Which state? ")

    location = get_location(city, state)
    if location is None:
        print("Location not found.")
        return

    weather = get_weather(
        location["latitude"], location["longitude"], trip["start_date"], trip["end_date"]
    )
    #print(weather)
    daily = weather["daily"]

    forecast = ""
    for day, high, low, code in zip(
        daily["time"], daily["temperature_2m_max"],
        daily["temperature_2m_min"], daily["weather_code"],
    ):
        forecast += f"{day}: high {high}°F, low {low}°F, {WMO_CODES.get(str(code), 'Unknown')}\n"

    print(ask_model(
        "You recommend what to wear based on the forecast and the user's plans. Be brief."
        "Use the following format:"
        "start date - end date            [temp:] temperature     [cond:] weather code     feels like/n"
        "/n"
        "Recommendation /n"
        "Your recommendation of what the individual should wear for the days listed above",
        f"{question}\n\nForecast for {city}, {state}:\n{forecast}",
    ))

if __name__ == "__main__":
    main()