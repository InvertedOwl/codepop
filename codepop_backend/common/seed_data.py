"""Data for `manage.py seed`: the Requirements Document's Test Data section.

- 7 regions (A-G), each with a supply hub in the listed city
- 20 stores in Region C
- 5 stores within 200 miles of Region C in each neighboring region.
  ASSUMPTION (Requirements "Areas Requiring Additional Requirements Gathering" #2):
  Region C's neighbors are F (Phoenix) and G (Boise). Change NEIGHBOR_STORES if the
  customer says otherwise.
"""

DENVER, BOISE, PHOENIX, CHICAGO, NEW_YORK, CHICAGO_TZ = (
    "America/Denver",
    "America/Boise",
    "America/Phoenix",
    "America/Chicago",
    "America/New_York",
    "America/Chicago",
)

# region letter: (hub name, address, time zone, lat, lng)
HUBS = {
    "A": ("Chicago Supply Hub", "Chicago, IL", CHICAGO, "41.878100", "-87.629800"),
    "B": ("New York Supply Hub", "New York, NY", NEW_YORK, "40.712800", "-74.006000"),
    "C": ("Logan Supply Hub", "Logan, UT", DENVER, "41.735500", "-111.834400"),
    "D": ("Dallas Supply Hub", "Dallas, TX", CHICAGO_TZ, "32.776700", "-96.797000"),
    "E": ("Atlanta Supply Hub", "Atlanta, GA", NEW_YORK, "33.749000", "-84.388000"),
    "F": ("Phoenix Supply Hub", "Phoenix, AZ", PHOENIX, "33.448400", "-112.074000"),
    "G": ("Boise Supply Hub", "Boise, ID", BOISE, "43.615000", "-116.202300"),
}

# The first store is THIS node's store (settings.NODE_ID).
# (name, address, time zone, lat, lng)
REGION_C_STORES = [
    ("CodePop Logan Main", "50 N Main St, Logan, UT", DENVER, "41.737000", "-111.833800"),
    ("CodePop North Logan", "1800 N Main St, North Logan, UT", DENVER, "41.769700", "-111.804700"),
    ("CodePop Smithfield", "100 S Main St, Smithfield, UT", DENVER, "41.838300", "-111.832700"),
    ("CodePop Hyde Park", "75 W Center St, Hyde Park, UT", DENVER, "41.798800", "-111.819100"),
    ("CodePop Providence", "20 S Main St, Providence, UT", DENVER, "41.706300", "-111.817200"),
    ("CodePop Hyrum", "60 E Main St, Hyrum, UT", DENVER, "41.634100", "-111.852400"),
    ("CodePop Wellsville", "15 S Main St, Wellsville, UT", DENVER, "41.638500", "-111.933800"),
    ("CodePop Brigham City", "200 S Main St, Brigham City, UT", DENVER, "41.510200", "-112.015500"),
    ("CodePop Tremonton", "100 N Tremont St, Tremonton, UT", DENVER, "41.711600", "-112.165500"),
    ("CodePop Ogden", "2400 Washington Blvd, Ogden, UT", DENVER, "41.223000", "-111.973800"),
    ("CodePop Layton", "500 N Main St, Layton, UT", DENVER, "41.060200", "-111.971100"),
    ("CodePop Bountiful", "50 W 500 S, Bountiful, UT", DENVER, "40.889400", "-111.880800"),
    ("CodePop Salt Lake City", "200 S State St, Salt Lake City, UT", DENVER, "40.760800", "-111.891000"),
    ("CodePop Sandy", "9400 S State St, Sandy, UT", DENVER, "40.564900", "-111.838900"),
    ("CodePop Lehi", "150 E Main St, Lehi, UT", DENVER, "40.391600", "-111.850800"),
    ("CodePop Orem", "800 N State St, Orem, UT", DENVER, "40.296900", "-111.694600"),
    ("CodePop Provo", "100 N University Ave, Provo, UT", DENVER, "40.233800", "-111.658500"),
    ("CodePop Park City", "500 Main St, Park City, UT", DENVER, "40.646100", "-111.498000"),
    ("CodePop Preston", "70 S State St, Preston, ID", BOISE, "42.096300", "-111.876600"),
    ("CodePop Richfield", "100 N Main St, Richfield, UT", DENVER, "38.772500", "-112.084100"),
]

NEIGHBOR_STORES = {
    "G": [
        ("CodePop Pocatello", "200 S Main St, Pocatello, ID", BOISE, "42.871300", "-112.445500"),
        ("CodePop Idaho Falls", "400 Park Ave, Idaho Falls, ID", BOISE, "43.491700", "-112.033900"),
        ("CodePop Twin Falls", "150 Main Ave N, Twin Falls, ID", BOISE, "42.562900", "-114.460900"),
        ("CodePop Burley", "1300 Overland Ave, Burley, ID", BOISE, "42.535700", "-113.792800"),
        ("CodePop Blackfoot", "100 W Bridge St, Blackfoot, ID", BOISE, "43.190500", "-112.345000"),
    ],
    "F": [
        ("CodePop Cedar City", "100 N Main St, Cedar City, UT", DENVER, "37.677500", "-113.061900"),
        ("CodePop St. George", "50 E St George Blvd, St. George, UT", DENVER, "37.096500", "-113.568400"),
        ("CodePop Kanab", "40 E Center St, Kanab, UT", DENVER, "37.047500", "-112.526300"),
        ("CodePop Hurricane", "30 S State St, Hurricane, UT", DENVER, "37.175300", "-113.289900"),
        ("CodePop Page", "700 N Navajo Dr, Page, AZ", PHOENIX, "36.914700", "-111.455800"),
    ],
}

# Hours in local time. Logan Main closes after midnight; Preston is closed Sundays.
DEFAULT_HOURS = ("07:00", "22:00")
SPECIAL_HOURS = {
    "CodePop Logan Main": {day: ("06:00", "01:00") for day in range(7)},
    "CodePop Preston": {day: ("08:00", "21:00") for day in range(6)},  # no Sunday row = closed
}

ALLERGENS = {
    "Cream": "dairy",
    "Whip": "dairy",
    "French Vanilla Creamer": "dairy",
    "Coconut Cream": "coconut",
    "Hazelnut": "tree nuts",
    "Choc Chip Cookie Dough": "wheat, dairy, soy",
    "Chocolate Milano": "dairy, soy",
    "White Chocolate": "dairy, soy",
}

# Menu drinks: (name, [(ingredient name, number of standard servings)])
MENU_DRINKS = [
    ("Dirty Dr. Pepper", [("Dr. Pepper", 1), ("Coconut", 1), ("Coconut Cream", 1)]),
    ("Vanilla Cream Rootbeer", [("Rootbeer", 1), ("Vanilla", 1), ("Cream", 1)]),
    ("Cherry Limeade", [("Sprite", 1), ("Cherry", 1), ("Lime", 1), ("Lime Wedge", 1)]),
    ("Tropical Dew", [("Mtn. Dew", 1), ("Mango", 1), ("Pineapple", 1)]),
    ("Berry Blast Lemonade", [("Lemonade", 1), ("Strawberry", 1), ("Raspberry", 1), ("Strawberry Puree", 1)]),
    ("Peach Fizz", [("Sprite", 1), ("Peach", 1), ("Peach Puree", 1)]),
    ("Coconut Lime Coke Zero", [("Coke Zero", 1), ("Coconut", 1), ("Lime", 1)]),
    ("Cotton Candy Fanta", [("Fanta", 1), ("Cotton Candy", 1), ("Sprinkles", 1)]),
    ("Huckleberry Sprite", [("Sprite", 1), ("Huckleberry", 1)]),  # out of stock at Logan Main (demo)
]

# Starting stock per store, in each category's unit, and the low-stock threshold.
STARTING_STOCK = {"soda": (5000, 640), "syrup": (500, 100), "cream": (300, 64), "add_in": (200, 40)}
# (store, ingredient, quantity) overrides to make availability visible in the demo.
STOCK_OVERRIDES = [
    ("CodePop Logan Main", "Huckleberry", 0),
    ("CodePop Logan Main", "Peach Puree", 30),  # low but not out
]
