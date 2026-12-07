"""IATA AHM 730 delay codes and BTS cancellation causes.

The numeric codes and their two-letter abbreviations come from the IATA Airport
Handling Manual (AHM 730). Codes that an airline defines internally (00-05) have
no standard two-letter form, so ``letter`` is ``None`` for those rows.

Cancellation causes follow the US BTS/14 CFR 234 reporting categories. There is
deliberately no "late-arriving aircraft" cancellation cause: that category only
exists for delays (BTS, "Understanding the Reporting of Causes of Flight Delays
and Cancellations").

Note on code 93: AHM 730 defines 93 as **RA**, "aircraft rotation, late arrival
of aircraft from another flight or previous sector". Some airline-internal
systems abbreviate it DL; this table keeps the published IATA two-letter form.
"""

DELAY_CODE_GROUPS = [
    "Airline internal",
    "Passengers and baggage",
    "Cargo and mail",
    "Aircraft and ramp handling",
    "Technical and aircraft equipment",
    "Damage and equipment failure",
    "Flight operations and crewing",
    "Weather",
    "ATFM / ATC / airport / authorities",
    "Reactionary / late arrival",
]

# (code, letter, description)
DELAY_CODES = [
    (0, None, "Airline internal code (carrier-defined)"),
    (1, None, "Airline internal code (carrier-defined)"),
    (2, None, "Airline internal code (carrier-defined)"),
    (3, None, "Airline internal code (carrier-defined)"),
    (4, None, "Airline internal code (carrier-defined)"),
    (5, None, "Airline internal code (carrier-defined)"),
    (6, "OA", "No gate/stand availability due to own airline activity"),
    (9, "SG", "Scheduled ground time less than declared minimum ground time"),
    (11, "PD", "Late check-in, acceptance after deadline"),
    (12, "PL", "Late check-in, congestion in check-in area"),
    (13, "PE", "Check-in error, passenger and baggage"),
    (14, "PO", "Oversales, booking errors"),
    (15, "PH", "Boarding, discrepancies and paging, missing checked-in passenger"),
    (16, "PS", "Commercial publicity/passenger convenience, VIP, press, ground meals"),
    (17, "PC", "Catering order, late or incorrect order given to supplier"),
    (18, "PB", "Baggage processing, sorting etc."),
    (19, "PW", "Reduced mobility, boarding/deboarding of passengers with reduced mobility"),
    (21, "CD", "Cargo documentation, errors etc."),
    (22, "CP", "Cargo late positioning"),
    (23, "CC", "Cargo late acceptance"),
    (24, "CI", "Inadequate packing"),
    (25, "CO", "Cargo oversales, booking errors"),
    (26, "CU", "Late preparation in warehouse"),
    (27, "CE", "Mail documentation, packing etc."),
    (28, "CL", "Mail late positioning"),
    (29, "CA", "Mail late acceptance"),
    (31, "GD", "Aircraft documentation late/inaccurate, weight and balance, manifest"),
    (32, "GL", "Loading/unloading, bulky or special load, lack of loading staff"),
    (33, "GE", "Loading equipment lack of or breakdown"),
    (34, "GS", "Servicing equipment lack of or breakdown"),
    (35, "GC", "Aircraft cleaning"),
    (36, "GF", "Fuelling/defuelling, fuel supplier"),
    (37, "GB", "Catering, late delivery or loading"),
    (38, "GU", "ULD lack of or unserviceability"),
    (39, "GT", "Technical equipment lack of or breakdown, e.g. pushback"),
    (41, "TD", "Aircraft defects"),
    (42, "TM", "Scheduled maintenance, late release"),
    (43, "TN", "Non-scheduled maintenance, special checks beyond the maintenance schedule"),
    (44, "TS", "Spares and maintenance equipment lack of or breakdown"),
    (45, "TA", "AOG spares to be carried to another station"),
    (46, "TC", "Aircraft change for technical reasons"),
    (47, "TL", "Standby aircraft lack of planned standby aircraft for technical reasons"),
    (48, "TV", "Scheduled cabin configuration/version adjustments"),
    (51, "DF", "Damage during flight operations, bird or lightning strike, turbulence"),
    (52, "DG", "Damage during ground operations, collisions, loading damage, towing"),
    (55, "ED", "Departure control automated system failure"),
    (56, "EC", "Cargo preparation/documentation automated system failure"),
    (57, "EF", "Flight plans automated system failure"),
    (58, "EO", "Other automated system failure"),
    (61, "FP", "Flight plan late completion or change, flight documentation"),
    (62, "FF", "Operational requirements, fuel, load alteration"),
    (63, "FT", "Late crew boarding or departure procedures"),
    (64, "FS", "Flight deck crew shortage, sickness, flight time limitations"),
    (65, "FR", "Flight deck crew special request beyond operational requirements"),
    (66, "FL", "Late cabin crew boarding or departure procedures"),
    (67, "FC", "Cabin crew shortage, sickness, flight time limitations"),
    (68, "FA", "Cabin crew error or special request"),
    (69, "FB", "Captain request for security check, extraordinary"),
    (71, "WO", "Weather at departure station"),
    (72, "WT", "Weather at destination station"),
    (73, "WR", "Weather en route or at alternate"),
    (75, "WI", "De-icing of aircraft, removal of ice and/or snow"),
    (76, "WS", "Removal of snow, ice, water and sand from airport"),
    (77, "WG", "Ground handling impaired by adverse weather conditions"),
    (81, "AT", "ATFM due to ATC en-route demand/capacity"),
    (82, "AX", "ATFM due to ATC staff/equipment en-route"),
    (83, "AE", "ATFM due to restriction at destination airport"),
    (84, "AW", "ATFM due to weather at destination"),
    (85, "AS", "Mandatory security"),
    (86, "AG", "Immigration, customs, health"),
    (87, "AF", "Airport facilities, parking stands, ramp congestion, gate limitations"),
    (88, "AD", "Restrictions at airport of destination"),
    (89, "AM", "Restrictions at airport of departure"),
    (91, "RL", "Load connection, awaiting load from another flight"),
    (92, "RT", "Through check-in error, passenger and baggage"),
    (93, "RA", "Aircraft rotation, late arrival of aircraft from a previous sector"),
    (94, "RS", "Cabin crew rotation, awaiting cabin crew from another flight"),
    (95, "RC", "Crew rotation, awaiting crew from another flight"),
    (96, "RO", "Operations control, re-routing, diversion, aircraft change"),
    (97, "MI", "Industrial action within own airline"),
    (98, "MO", "Industrial action outside own airline, excluding ATS"),
    (99, "MX", "Other reason not matching any code above"),
]

DEFAULT_DELAY_CODE = 93


def group_for(code):
    """Return the AHM 730 group name for a numeric code."""
    if 0 <= code <= 9:
        return DELAY_CODE_GROUPS[0]
    if 11 <= code <= 19:
        return DELAY_CODE_GROUPS[1]
    if 21 <= code <= 29:
        return DELAY_CODE_GROUPS[2]
    if 31 <= code <= 39:
        return DELAY_CODE_GROUPS[3]
    if 41 <= code <= 48:
        return DELAY_CODE_GROUPS[4]
    if 51 <= code <= 58:
        return DELAY_CODE_GROUPS[5]
    if 61 <= code <= 69:
        return DELAY_CODE_GROUPS[6]
    if 71 <= code <= 77:
        return DELAY_CODE_GROUPS[7]
    if 81 <= code <= 89:
        return DELAY_CODE_GROUPS[8]
    if 91 <= code <= 99:
        return DELAY_CODE_GROUPS[9]
    return None


_CODE_INDEX = {code: (letter, description) for code, letter, description in DELAY_CODES}


def _row(code, letter, description):
    return {
        "code": code,
        "letter": letter,
        "group": group_for(code),
        "description": description,
        "display": f"{code:02d}" + (f" ({letter})" if letter else ""),
    }


def lookup(code):
    """Return the delay-code row for a numeric code, or None when unknown."""
    try:
        code = int(code)
    except (TypeError, ValueError):
        return None
    entry = _CODE_INDEX.get(code)
    if entry is None:
        return None
    return _row(code, *entry)


def all_codes():
    return [_row(*item) for item in DELAY_CODES]


def grouped_codes():
    codes = all_codes()
    return [
        {
            "group": group,
            "codes": [code for code in codes if code["group"] == group],
        }
        for group in DELAY_CODE_GROUPS
    ]


# ---------------------------------------------------------------------------
# BTS / 14 CFR 234 cancellation causes
# ---------------------------------------------------------------------------
CANCELLATION_CAUSES = [
    {
        "code": "A",
        "category": "Air Carrier",
        "description": (
            "Within the airline's control: maintenance, crew, aircraft cleaning, "
            "baggage loading, fuelling, and similar operational decisions."
        ),
    },
    {
        "code": "B",
        "category": "Weather",
        "description": (
            "Significant meteorological conditions that delay or prevent the "
            "operation of a flight."
        ),
    },
    {
        "code": "C",
        "category": "National Aviation System (ATC)",
        "description": (
            "Airport operations, heavy traffic volume, air traffic control and "
            "non-extreme weather that slows the system."
        ),
    },
    {
        "code": "D",
        "category": "Security",
        "description": (
            "Terminal evacuation, screening equipment failure, security breach or "
            "screening queues over 29 minutes."
        ),
    },
]

DEFAULT_CANCELLATION_CAUSE = "Air Carrier"

_CAUSE_ALIASES = {
    "air carrier": "Air Carrier",
    "carrier": "Air Carrier",
    "airline": "Air Carrier",
    "weather": "Weather",
    "extreme weather": "Weather",
    "national aviation system": "National Aviation System (ATC)",
    "national aviation system (atc)": "National Aviation System (ATC)",
    "nas": "National Aviation System (ATC)",
    "atc": "National Aviation System (ATC)",
    "security": "Security",
}


def normalise_cancel_cause(value):
    """Return the canonical BTS category, or None for an unknown value."""
    if value is None:
        return DEFAULT_CANCELLATION_CAUSE
    return _CAUSE_ALIASES.get(str(value).strip().lower())


def cause_code_for(category):
    for item in CANCELLATION_CAUSES:
        if item["category"] == category:
            return item["code"]
    return None
