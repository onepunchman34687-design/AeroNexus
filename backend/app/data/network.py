"""Real airports, carriers and one operating day of rotations.

Identifiers are the real ones:

* IATA location code (3 letters) and ICAO location indicator (4 letters);
* country, UTC offset in hours (can be fractional), coordinates, terminal count
  and runway count as published in the AIP/airport fact sheets;
* managing/hub carrier where the simulated network has one based at the station
  (``None`` for stations that are destinations only in this network).

Rotations are defined as a chain of legs. The seed computes each departure from
the previous arrival plus the type's minimum turnaround, so an airframe can
never be double-booked and the block/turnaround maths is auditable.
"""

# (code, icao, name, city, country, utc_offset, lat, lon, terminals, runways, hub_carrier)
AIRPORTS = [
    ("HYD", "VOHS", "Rajiv Gandhi International Airport", "Hyderabad", "India", 5.5, 17.2403, 78.4294, 1, 2, "AI"),
    ("BOM", "VABB", "Chhatrapati Shivaji Maharaj International Airport", "Mumbai", "India", 5.5, 19.0887, 72.8679, 2, 2, "AI"),
    ("VTZ", "VOVZ", "Visakhapatnam Airport", "Visakhapatnam", "India", 5.5, 17.7212, 83.2245, 1, 1, "6E"),
    ("DEL", "VIDP", "Indira Gandhi International Airport", "Delhi", "India", 5.5, 28.5562, 77.1000, 3, 3, "AI"),
    ("DXB", "OMDB", "Dubai International Airport", "Dubai", "United Arab Emirates", 4.0, 25.2532, 55.3657, 3, 2, "EK"),
    ("AUH", "OMAA", "Zayed International Airport", "Abu Dhabi", "United Arab Emirates", 4.0, 24.4330, 54.6511, 3, 2, "EY"),
    ("DOH", "OTHH", "Hamad International Airport", "Doha", "Qatar", 3.0, 25.2731, 51.6081, 1, 2, "QR"),
    ("LHR", "EGLL", "London Heathrow Airport", "London", "United Kingdom", 0.0, 51.4700, -0.4543, 4, 2, "BA"),
    ("FRA", "EDDF", "Frankfurt Airport", "Frankfurt", "Germany", 1.0, 50.0379, 8.5622, 2, 4, "LH"),
    ("CDG", "LFPG", "Paris Charles de Gaulle Airport", "Paris", "France", 1.0, 49.0097, 2.5479, 3, 2, None),
    ("AMS", "EHAM", "Amsterdam Airport Schiphol", "Amsterdam", "Netherlands", 1.0, 52.3105, 4.7683, 1, 6, None),
    ("SIN", "WSSS", "Singapore Changi Airport", "Singapore", "Singapore", 8.0, 1.3644, 103.9915, 4, 2, "SQ"),
    ("JFK", "KJFK", "John F. Kennedy International Airport", "New York", "United States", -5.0, 40.6413, -73.7781, 6, 4, None),
    ("LAX", "KLAX", "Los Angeles International Airport", "Los Angeles", "United States", -5.0, 33.9416, -118.4085, 9, 4, None),
    ("NRT", "RJAA", "Narita International Airport", "Tokyo", "Japan", 9.0, 35.7719, 140.3928, 3, 2, None),
    ("SYD", "YSSY", "Sydney Kingsford Smith Airport", "Sydney", "Australia", 11.0, -33.9399, 151.1753, 3, 3, None),
    ("IST", "LTFM", "Istanbul Airport", "Istanbul", "Turkey", 3.0, 41.2753, 28.7519, 1, 5, "TK"),
    ("HKG", "VHHH", "Hong Kong International Airport", "Hong Kong", "Hong Kong SAR", 8.0, 22.3080, 113.9185, 1, 3, "CX"),
]

# Per-code reference detail, so an Airport row keeps only what the demo needs
# (code, name, city, country) and still reports the published identifiers.
AIRPORT_META = {
    code: {
        "icao_code": icao,
        "timezone_offset": offset,
        "terminals": terminals,
        "runway_count": runways,
        "hub_airline_code": hub,
    }
    for (code, icao, _name, _city, _country, offset, _lat, _lon, terminals, runways, hub) in AIRPORTS
}

# (iata, icao, name, country)
AIRLINES = [
    ("AI", "AIC", "Air India", "India"),
    ("6E", "IGO", "IndiGo", "India"),
    ("EK", "UAE", "Emirates", "United Arab Emirates"),
    ("QR", "QTR", "Qatar Airways", "Qatar"),
    ("LH", "DLH", "Lufthansa", "Germany"),
    ("SQ", "SIA", "Singapore Airlines", "Singapore"),
    ("BA", "BAW", "British Airways", "United Kingdom"),
    ("EY", "ETD", "Etihad Airways", "United Arab Emirates"),
    ("TK", "THY", "Turkish Airlines", "Turkey"),
    ("CX", "CPA", "Cathay Pacific", "Hong Kong SAR"),
]

AIRLINE_META = {
    iata: {"icao_code": icao, "country": country}
    for (iata, icao, _name, country) in AIRLINES
}

# The original demo airports keep the exact first 15 gate rows so the baseline
# IDs used by the cascade checks never move.
GATE_POOLS = {
    "HYD": ("T1", ["B1", "B2", "B3", "B4", "B5"]),
    "BOM": ("T2", ["C1", "C2", "C3", "C4", "C5"]),
    "VTZ": ("T1", ["D1", "D2", "D3", "D4", "D5"]),
    "DEL": ("T3", ["A1", "A2", "A3", "A4", "A5", "A6"]),
    "DXB": ("T3", ["E1", "E2", "E3", "E4", "E5", "E6"]),
    "AUH": ("T3", ["U1", "U2", "U3", "U4", "U5"]),
    "DOH": ("T1", ["Q1", "Q2", "Q3", "Q4"]),
    "LHR": ("T5", ["H1", "H2", "H3", "H4", "H5", "H6"]),
    "FRA": ("T1", ["F1", "F2", "F3", "F4", "F5"]),
    "CDG": ("T2", ["P1", "P2", "P3", "P4"]),
    "AMS": ("T1", ["M1", "M2", "M3", "M4", "M5"]),
    "SIN": ("T3", ["S1", "S2", "S3", "S4", "S5", "S6"]),
    "JFK": ("T4", ["J1", "J2", "J3", "J4", "J5", "J6"]),
    "LAX": ("TB", ["L1", "L2", "L3", "L4", "L5", "L6"]),
    "NRT": ("T1", ["N1", "N2", "N3", "N4", "N5"]),
    "SYD": ("T1", ["Y1", "Y2", "Y3", "Y4", "Y5"]),
    "IST": ("T1", ["I1", "I2", "I3", "I4", "I5"]),
    "HKG": ("T1", ["K1", "K2", "K3", "K4"]),
}

# Widebody minimum turnaround is the industry norm (90-120 min); narrowbody
# turnarounds are 45-50 min for the A320 family.
ROTATIONS = [
    {
        "tail": "VT-IXA", "airline": "AI", "type": "Airbus A320neo", "turn": 45,
        "start": "06:00",
        "legs": [
            ("AI501", "HYD", "DEL", 130, 168),
            ("AI502", "DEL", "BOM", 130, 171),
            ("AI503", "BOM", "HYD", 90, 152),
        ],
    },
    {
        "tail": "VT-IXB", "airline": "AI", "type": "Airbus A320neo", "turn": 45,
        "start": "07:15",
        "legs": [
            ("AI511", "DEL", "HYD", 130, 161),
            ("AI512", "HYD", "BOM", 90, 158),
            ("AI513", "BOM", "DEL", 130, 172),
        ],
    },
    {
        "tail": "VT-IXC", "airline": "AI", "type": "Airbus A321neo", "turn": 50,
        "start": "05:30",
        "legs": [
            ("AI521", "BOM", "DEL", 130, 186),
            ("AI522", "DEL", "HYD", 130, 178),
            ("AI523", "HYD", "VTZ", 75, 74),
            ("AI524", "VTZ", "HYD", 75, 71),
        ],
    },
    {
        "tail": "VT-IXD", "airline": "AI", "type": "Airbus A320neo", "turn": 45,
        "start": "15:00",
        "legs": [
            ("AI531", "DEL", "BOM", 130, 165),
            ("AI532", "BOM", "HYD", 90, 149),
            ("AI533", "HYD", "DEL", 130, 167),
        ],
    },
    {
        "tail": "VT-6EA", "airline": "6E", "type": "Airbus A320neo", "turn": 45,
        "start": "06:30",
        "legs": [
            ("6E201", "HYD", "BOM", 90, 180),
            ("6E202", "BOM", "VTZ", 100, 168),
            ("6E203", "VTZ", "HYD", 75, 159),
            ("6E204", "HYD", "DEL", 130, 186),
        ],
    },
    {
        "tail": "VT-6EB", "airline": "6E", "type": "Airbus A320neo", "turn": 45,
        "start": "09:00",
        "legs": [
            ("6E211", "BOM", "HYD", 90, 180),
            ("6E212", "HYD", "VTZ", 75, 165),
            ("6E213", "VTZ", "BOM", 100, 172),
        ],
    },
    {
        "tail": "VT-6EC", "airline": "6E", "type": "Airbus A321neo", "turn": 50,
        "start": "14:00",
        "legs": [
            ("6E221", "DEL", "BOM", 130, 220),
            ("6E222", "BOM", "HYD", 90, 186),
            ("6E223", "HYD", "BOM", 90, 184),
        ],
    },
    {
        "tail": "A6-EKA", "airline": "EK", "type": "Boeing 777-300ER", "turn": 90,
        "start": "02:30",
        "legs": [
            ("EK501", "DXB", "BOM", 185, 352),
            ("EK502", "BOM", "DXB", 180, 341),
            ("EK503", "DXB", "DEL", 200, 366),
            ("EK504", "DEL", "DXB", 195, 358),
        ],
    },
    {
        "tail": "A6-EKB", "airline": "EK", "type": "Boeing 777-300ER", "turn": 90,
        "start": "03:00",
        "legs": [
            ("EK511", "DXB", "LHR", 450, 354),
            ("EK512", "LHR", "DXB", 420, 336),
            ("EK513", "DXB", "BOM", 185, 328),
        ],
    },
    {
        "tail": "A7-BQA", "airline": "QR", "type": "Boeing 787-9", "turn": 90,
        "start": "01:30",
        "legs": [
            ("QR501", "DOH", "DEL", 240, 250),
            ("QR502", "DEL", "DOH", 225, 238),
            ("QR503", "DOH", "BOM", 195, 246),
        ],
    },
    {
        "tail": "G-STBA", "airline": "BA", "type": "Boeing 787-9", "turn": 90,
        "start": "07:00",
        "legs": [
            ("BA501", "LHR", "JFK", 465, 214),
            ("BA502", "JFK", "LHR", 420, 206),
        ],
    },
    {
        "tail": "G-STBB", "airline": "BA", "type": "Boeing 777-300ER", "turn": 90,
        "start": "08:30",
        "legs": [
            ("BA511", "LHR", "CDG", 80, 240),
            ("BA512", "CDG", "LHR", 85, 231),
            ("BA513", "LHR", "FRA", 90, 236),
        ],
    },
    {
        "tail": "D-AIXA", "airline": "LH", "type": "Airbus A350-900", "turn": 90,
        "start": "06:00",
        "legs": [
            ("LH501", "FRA", "JFK", 510, 268),
            ("LH502", "JFK", "FRA", 450, 259),
        ],
    },
    {
        "tail": "9V-SMA", "airline": "SQ", "type": "Airbus A350-900", "turn": 90,
        "start": "00:30",
        "legs": [
            ("SQ501", "SIN", "HKG", 235, 263),
            ("SQ502", "HKG", "SIN", 240, 258),
            ("SQ503", "SIN", "SYD", 465, 253),
        ],
    },
    {
        "tail": "9V-SMB", "airline": "SQ", "type": "Airbus A350-900", "turn": 90,
        "start": "08:00",
        "legs": [
            ("SQ511", "SIN", "BOM", 320, 281),
            ("SQ512", "BOM", "SIN", 325, 274),
        ],
    },
    {
        "tail": "A6-EYA", "airline": "EY", "type": "Boeing 787-9", "turn": 90,
        "start": "07:30",
        "legs": [
            ("EY501", "AUH", "BOM", 195, 262),
            ("EY502", "BOM", "AUH", 190, 255),
            ("EY503", "AUH", "DEL", 210, 268),
        ],
    },
    {
        "tail": "TC-JJA", "airline": "TK", "type": "Airbus A330-300", "turn": 90,
        "start": "01:00",
        "legs": [
            ("TK501", "IST", "DEL", 375, 289),
            ("TK502", "DEL", "IST", 360, 281),
            ("TK503", "IST", "DXB", 270, 276),
        ],
    },
    {
        "tail": "B-HNA", "airline": "CX", "type": "Airbus A330-300", "turn": 90,
        "start": "00:30",
        "legs": [
            ("CX501", "HKG", "SIN", 240, 262),
            ("CX502", "SIN", "HKG", 245, 257),
            ("CX503", "HKG", "NRT", 250, 248),
        ],
    },
    {
        "tail": "B-HNB", "airline": "CX", "type": "Airbus A330-300", "turn": 90,
        "start": "07:00",
        "legs": [
            ("CX511", "HKG", "BOM", 315, 241),
            ("CX512", "BOM", "HKG", 320, 236),
        ],
    },
    {
        "tail": "VT-6ED", "airline": "6E", "type": "Airbus A320neo", "turn": 45,
        "start": "19:00",
        "legs": [
            ("6E231", "HYD", "BOM", 90, 179),
            ("6E232", "BOM", "DEL", 130, 188),
        ],
    },
    {
        "tail": "VT-IXE", "airline": "AI", "type": "Airbus A320neo", "turn": 45,
        "start": "19:30",
        "legs": [
            ("AI541", "BOM", "VTZ", 100, 79),
            ("AI542", "VTZ", "HYD", 75, 68),
        ],
    },
    {
        "tail": "VT-6EE", "airline": "6E", "type": "Airbus A320neo", "turn": 45,
        "start": "16:00",
        "legs": [
            ("6E241", "VTZ", "HYD", 75, 160),
            ("6E242", "HYD", "BOM", 90, 178),
        ],
    },
    # AMS and LAX are served so every seeded station has movements on the day.
    {
        "tail": "G-TTNA", "airline": "BA", "type": "Airbus A320neo", "turn": 45,
        "start": "06:45",
        "legs": [
            ("BA439", "AMS", "LHR", 75, 158),
            ("BA438", "LHR", "AMS", 70, 162),
        ],
    },
    {
        "tail": "G-STBC", "airline": "BA", "type": "Boeing 777-300ER", "turn": 90,
        "start": "00:30",
        "legs": [
            ("BA268", "LAX", "LHR", 600, 214),
            ("BA269", "LHR", "LAX", 615, 221),
        ],
    },
]

# Passengers booked across two flights. (reference, name, inbound, onward)
CONNECTIONS = [
    ("PAX021", "Ishaan Kapoor", "6E201", "6E202"),
    ("PAX022", "Fatima Al Mansoori", "EK511", "BA513"),
    ("PAX023", "Lukas Weber", "QR501", "AI502"),
    ("PAX024", "Sophie Laurent", "LH501", "LH502"),
    ("PAX025", "Kenji Tanaka", "CX501", "SQ503"),
    ("PAX026", "Amelia Clarke", "SQ511", "AI532"),
    ("PAX027", "Omar Haddad", "TK501", "AI502"),
    ("PAX028", "Nadia Petrova", "AI511", "AI512"),
    ("PAX029", "Ravi Menon", "AI501", "AI502"),
    ("PAX030", "Grace Okafor", "EK501", "EK502"),
]

# Standalone bookings that do not connect. (reference, name, flight)
SINGLE_BOOKINGS = [
    ("PAX031", "Hiroshi Sato", "CX503"),
    ("PAX032", "Elena Rossi", "BA501"),
    ("PAX033", "Mohammed Ali", "TK503"),
]

CREW_FIRST_NAMES = [
    "Aarav", "Isabelle", "Mateo", "Chloe", "Omar", "Hana", "Lucas", "Amara",
    "Nikolai", "Priya", "Daniel", "Mei", "Yusuf", "Sofia", "Ethan", "Anaya",
    "Marco", "Leila", "Jonas", "Grace", "Rahul", "Ingrid", "Tariq", "Elena",
]
CREW_LAST_NAMES = [
    "Mehta", "Dubois", "Alvarez", "Nakamura", "Haddad", "Kaur", "Schmidt",
    "Okafor", "Petrov", "Nair", "Clarke", "Chen", "Rahman", "Rossi", "Walker",
    "Iyer", "Bianchi", "Hassan", "Larsen", "Adeyemi", "Kapoor", "Svensson",
    "Farouk", "Costa",
]

# Departures that receive an artificial gate window for the day, used only to
# keep the gate pools honest. Real gate assignment is computed in seed.py.
