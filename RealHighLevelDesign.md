# **Code Pop High-Level Design Document**

**1\. Introduction**

* Purpose  
* Scope  
* Audience  

**2\. System Overview**

* Problem Statement  
* Proposed Solution  
* Hardware Platform  
  * Mobile
  * Laptop / Desktop
  * Store Nodes & Automated Kiosks
  * Regional Supply Hub Infrastructure

**3\. Architecture Design**

* Architecture Overview  
* Component Diagram  
* Technology Stack  
  * Frontend: React  
  * Backend: Django  
  * Database: PostgreSQL  
  * Artificial Intelligence (AI), including Supply Usage Forecasting  

**4\. Modules and Components (Internal Interfaces)**

* User Management Module  
* Soda Catalog Module  
* Order Management Module  
* AI Recommendation Module  
* AI Chatbot Module  
* Machine Maintenance Module  
* Supply Forecasting Module  

**5\. Data Design**

* Data Model: Key entities and relationships  
* Database Design: PostgreSQL, relationships, and indexes  
* Data Access Layer: Data distribution, synchronization, offline operation, CSV imports, encryption, and access control  

**6\. Integration Points (External Interfaces)**

* Payment System: Stripe  
* Geolocation: Mapbox  
* AI Chatbot: DialoGPT  
* Notifications  
  * Push: Firebase Cloud Messaging (FCM)  
  * Email: Django  

**7\. User Interface (UI) Design Overview**

* UI/UX Principles  
* Design Language  
* Navigation Flow and Contents  
* Mockups  

**8\. Input and Output (I/O)**

* Input  
* Output  

**9\. Security and Privacy**

* Authentication and Authorization  
* Data Encryption  
* Compliance  
* Sensitive Data  
* Privacy  

**10\. Testing Strategy**

* Unit Testing  
* Manual & Integration Testing  

**11\. Risks and Mitigations**

* User Geolocation  
* User Input (AI)  
* Payment Information  
* Allergies  
* User Information  
* Store Revenue Information  
* Legal Issues  
* Hacked Store  
* Fake Timestamps  
* Conflicting Data  
* Slow Updates  
* Role or Scope Bypass  
* Fake Supply Requests or Machine Records  
* Interactions Diagram  

---

## **1\. Introduction**

* **Purpose**: This document provides an architectural reference for developers building the CodePop platform, ensuring that independent development teams maintain strict alignment across frontend, store-level, and regional logistics systems. It establishes technical standards for decentralized store nodes, regional supply hub routing, machine maintenance tracking, and multi-tenant access control.  

* **Scope**: The scope encompasses the full software lifecycle of the nationwide CodePop platform. It covers peer-to-peer (P2P) store node synchronization, 7 regional supply hub interfaces, seasonal supply usage forecasting from CSV files, repair route scheduling, automated machine fail-safe constraints, and role-based data isolation.  

* **Audience**: This document is intended for software developers, system architects, regional supply chain managers (logistics\_manager), field technicians (repair\_staff), and project stakeholders across all 7 operational regions.

## **2\. System Overview**

* **Problem Statement**: In the world of dirty soda shops, there are too many options and many long lines, resulting in a confusing and overwhelming customer experience. Furthermore, as retail operations expand nationally, traditional centralized server architectures introduce single points of failure, severe network latency, and rigid administrative bottlenecks. Managing multi-store supply chains across vast geographic distances leads to ingredient shortages, uncoordinated machine maintenance, and inefficient travel scheduling for field technicians without specialized oversight tools.  
* **Proposed Solution**: CodePop will provide a simple, AI-powered ordering experience to help eliminate the confusion and pressure typically associated with dirty soda shops. To support nationwide expansion without central server dependence, CodePop implements a **decentralized, peer-to-peer (P2P) multi-store network**. The system incorporates **7 regional supply hubs** managed by logistics\_manager accounts using seasonal time-series forecasts of supply usage built from CSV logs, automated machine maintenance tracking and travel route optimization managed by repair\_staff, automated fail-safe machine shutdowns, and intelligent store suggestions for customers based on location, preferred pickup times, or store preferences.  
* **Hardware Platform**: CodePop is designed to be accessible to a wide variety of users. Our goal is to create software that is easy/quick to use. This section outlines the hardware platforms CodePop could be built on, including priorities and possibilities:  
  * **Mobile**:  
    * **App**: CodePop’s priority hardware will be a mobile application. Phones are generally very easy to use and carry around. Since users will need to travel to a CodePop location to pick up their drinks, having a device they can easily bring with them is essential. Touchscreens make it easy for users to navigate the app quickly. A mobile app is more prioritized than a website because we believe it best fits the client’s needs.  
    * **Website**: The mobile app can be converted to a mobile-optimized website with the same functionality and layout as the app. To ensure accessibility, the app and website will be designed to work on both Android and iOS devices. However, due to easier testing methods, we will begin by developing the app for Android.  
    * **Touchscreen**: Since touchscreen functionality is key to accessibility and usability, it will be prioritized in the app’s UI. Buttons and sections will be larger in size to make them easy to tap without zooming in. Other actions, such as swiping and holding, will also be considered.  
    * **Gestures**: Gestures will not be included in the first version of the app. They are less reliable than touchscreen interactions, and our focus will remain on perfecting the core features of the app instead.  
    * **Portrait vs. Landscape**: The app/website will be optimized for portrait mode to allow easy access to all points of the screen and to enable comfortable use with one hand. Landscape mode may be considered in future versions or when laptop/desktop accessibility is introduced.  
  * **Laptop / Desktop**:  
    * **Website**: While phones are the primary use-case for the customer-facing CodePop app/website, a laptop/desktop customer UI will not be a high priority initially. A desktop-friendly customer UI may be added after mobile functionality is complete, provided it doesn't divert resources from more critical features. Laptop/desktop customer access will be limited to the website only, not an app, to avoid over-scoping.  
    * **Touchscreen Laptops**: Although touchscreen laptops exist, their dimensions differ significantly from mobile devices, and they will not be prioritized in the initial development phase. Their prioritization will remain consistent with every other laptop device.  
    * **Administrative Workstations**: Laptop and desktop web interfaces serve as primary workstations for administrative roles. Specifically, logistics\_manager users rely on desktop displays to upload supply usage CSV files, view seasonal forecasts of each store's supply usage, and manage regional supply hub distribution across 1,000-mile boundaries. Similarly, repair\_staff users utilize workstation dashboards to import maintenance CSV logs and run route optimization algorithms for field service planning.  
  * **Store Nodes & Automated Kiosks**:  
    * **On-Site Touchscreen Kiosks & Automated Fountain Hardware**: Each physical store location houses localized store-node hardware and automated beverage preparation kiosks. These machines feature integrated touchscreens for customer order check-in/pickup code entry, automated ingredient dispensing, and automated safety timers that execute immediate machine shutdowns if a "warning" status is not serviced within permitted thresholds.  
  * **Regional Supply Hub Infrastructure**:  
    * **Hub Terminals**: Dedicated regional supply hub hardware terminals deployed across the 7 designated US supply regions (Regions A–G: Chicago, New Jersey, Logan, Dallas, Atlanta, Phoenix, Boise) to facilitate inter-hub and hub-to-store logistics coordination within 1,000-mile operating radiuses.
   

## **3\. Architecture Design**

**3.1 Architecture Overview**

CodePop will use a distributed client-server architecture with modular store components and regional peer-to-peer communication.

The customer-facing application will communicate with backend services responsible for accounts, orders, AI functionality, payments, and other shared services. Individual CodePop stores will maintain their own local store systems for operations such as inventory, order fulfillment, machine management, and pickup management.

Unlike a traditional centralized client-server system, CodePop will not rely on a single central server for communication between stores. Stores within the same region will be able to communicate directly with one another and with their regional supply hub. This allows individual stores to continue operating during temporary network outages and synchronize their state when connectivity is restored.

At a high level, the architecture can be divided into four areas:
- Client: Customer and administrative web interfaces
- Backend Services: Shared application functionality such as accounts, orders, AI, and payments
- Store Systems: Local systems responsible for individual store operations
- Regional Systems: Store-to-store communication and supply-hub coordination

This architecture was selected because it accommodates the project's requirement for a nationwide multi-store system while also supporting decentralized operation and local store autonomy.   
  
### **3.2 Component Diagram**

Diagram showing major system components and their relationships.

![Component Diagram](misc/RealHighLevelDesign_ArchitectureDesign_ComponentDiagram.png)

### Component Responsibilities
**CodePop Web Application**
Provides the user interface for customers and authorized CodePop personnel. The interface will be responsive so that it can be accessed from mobile devices, tablets, and desktop browsers.

**Backend Services**
Provides shared application functionality and serves as the primary interface between clients and the application's business logic.

**Account & Authentication**
Handles user accounts, authentication, preferences, and authorization.

**Order Management**
Handles creation and management of customer orders and communicates with the appropriate store system for fulfillment.

**AI Services**
Provides the project's AI functionality, including personalized drink recommendations, drink generation, the customer support chatbot, and the seasonal supply usage forecasting model used by logistics managers and store inventory tracking.

**Payment Processing**
Handles communication with the payment-processing system and provides payment status to the order system.

**Dashboard Services**
Provides the data and functionality required by the various administrative dashboards.

**Store System**
Represents the software running at an individual CodePop location. Each store maintains its own local operational functionality.

**Inventory**
Maintains the store's ingredient and supply information.

**Machine Management**
Tracks automated drink-making machines and their operational/maintenance states.

**Pickup / Cooler Management**
Manages completed orders waiting for customer pickup.

**Local Order Processing**
Handles fulfillment of orders at the individual store.

**Regional Communication**
Provides communication between stores within the same region and between stores and their regional supply hub.

**Regional Supply Hub**
Coordinates supply information and logistics for the stores assigned to that region.

### **3.3 Technology Stack**:  
The following technologies are proposed for the initial implementation of CodePop.

#### **Frontend - React Native (Expo)**

  React Native with Expo will be used to develop the CodePop client. One codebase builds the iOS and Android apps and the website (Expo's web target), matching the Low Level Design.

  React Native was selected because:
  - It supports component-based user interface development.
  - It is well suited for responsive web applications.
  - It has broad community and library support.
  - Components can be reused across customer and administrative interfaces.
  - It integrates well with backend APIs.
  
  The application will be designed to support the required desktop and mobile browser environments.

#### **Backend - Django(Backend)**

  Django will be used for the primary backend application.

  Django was selected because:
  - It provides a mature web application framework.
  - It includes built-in authentication functionality.
  - It provides tools for handling database-backed applications.
  - It is written in Python, which allows integration with the project's AI and machine-learning functionality.
  - The development team already has experience with Python.
  
  Django will provide the primary API and application services used by the frontend.
    
#### **Database - PostgreSQL(Database):**  

  PostgreSQL will be used for persistent application data.

  PostgreSQL was selected because CodePop has many interconnected data types, including:
  - Customers
  - Orders
  - Drinks
  - Stores
  - Employees
  - Inventory
  - Machines
  - Maintenance records
  - Supply hubs
  - Regional relationships

  A relational database is appropriate because these entities have well-defined relationships with one another.

  PostgreSQL also integrates well with Django and provides a mature and scalable database platform.
  
#### **Artificial Intelligence (AI)**:  

  Scikit-Learn will be used where appropriate for the project's machine-learning functionality.

  Python provides a natural integration point between Django and the AI components because Django itself is Python-based.

  Potential AI functionality includes:
  - Personalized drink recommendations
  - Drink generation/recommendation
  - Supply usage forecasting

  **Supply Usage Forecasting:** Syrup and add-in consumption is seasonal, so supply usage is forecast with a seasonal time-series model such as Prophet or SARIMA (e.g., the `prophet` or `statsmodels` Python libraries). The model is fit to each store's usage history for each supply item and predicts daily usage for the upcoming month. A large language model is not used for forecasting. The same model serves both the logistics manager's regional forecast and the store-level low-inventory prediction.

  The exact machine-learning models used for the remaining features will be determined as the corresponding functionality is developed.

  The architecture intentionally treats AI as a separate component rather than embedding machine-learning logic directly into the ordering or inventory components. This allows AI functionality to be modified or replaced without requiring major changes to the rest of the application.

## **4\. Modules and Components (Internal Interfaces)** 

* **User Management Module:** Manages customer profiles, authentication, and user interactions.  
  * Responsibilities  
    * User registration and login
      * Includes email confirmation
      * Authenticates users and manages sessions so that users are not required to reenter their username/email and password every time they open the app
      * Manages which interfaces the user will have access to (i.e. manager dashboard, if applicable)
    * Profile management
      * Handles the deletion and editing of customer profiles by users
      * Allows admins of individual stores to manage accounts for their store, including viewing user data, deleting problematic accounts, and adding a manager account
      * Allows super admins to perform the same actions as admins for any store
    * Preferences and order history
      * Handles the storage and retrieval of user data and past drink order history
      * Handles storing favorite/saved drinks and retrieving them
      * Handles storing the user's ratings for past drinks
  * Components  
    * User service: Handles user data storage and retrieval
    * Authentication service: Manages login, authorization, sessions, and secure password management
    * Recommendation service: Manages ratings, favorites, and order history
   
* **Soda Catalog Module:** Manages the inventory of soda products and custom drink options.  
  * Responsibilities
    * Product listing and categorization
      * Retrieves the listing of existing pre-made dirty soda options and details of each, including an icon, product name, and add-ins
      * Retrieves individual products including sodas, syrups, and add-ins, which are stored in CSV files organized by category
    * Custom drink creation
      * Manages storing the options the user selects for their drink on the ordering screen, including drink size, ice level, soda, syrups, and add-ins
    * Inventory Management
      * Handles storing and retrieving the quantities of each product in a store's inventory, as well as the date and time that the information of each product was updated
      * Sends a notification to the manager/admin dashboard if the quantity/stock of a product drops below its respective threshold level
      * Uses the supply usage forecast (see Supply Forecasting Module) to warn the manager before a product is expected to run low
      * Handles updating the quantity of each product when used in an order or when the manager/admin marks it as restocked
        * If an order is canceled before starts being made, the module will not decrease the stock of the ordered products
  * Components  
    * Product service: Manages operations for soda products such as pre-made dirty soda options and individual sodas, syrups, and add-ins
    * Customization service: Allows users to create custom sodas
    * Inventory service: Tracks stock levels and alerts for low inventory
* **Order Management Module:** Handles the order lifecycle from creation to delivery.  
  * Responsibilities  
    * Order placement and tracking
      * Handles the creation of orders using the user's custom selections or pre-made dirty soda configurations
      * Manages updating the status of orders (i.e. waiting, in progress, ready)
    * Payment processing
      * Handles storing and retrieving payment for orders
      * Handles refund processing
        * If the user cancels an order before its drinks have started being made, the payment is refunded immediately and automatically
        * Once a drink has started being made, the order can no longer be canceled or refunded; a wrong drink can instead be remade through the AI Chatbot Module
      * Uses Stripe to manage and verify payments
    * Order completion scheduling
      * Handles scheduling of orders at times in the future while the store is open should the user prefer to pick up the drink at a much later time than when the drink is ordered, even if nearby
      * If the user grants location permissions, this module will use geolocation to determine when to start making the soda (generally if the user is within 500 yards of the store at the scheduled time)
      * If the user does not grant location permissions, they may press a button that allows them to start the order immediately.
        * Also provides a list of CodePop stores in order of location (or, if the user does not grant location permissions, provides a list of all stores), along with pickup time, and handles sending each order to the selected store
  * Components
    * Order service: Manages order placement and status tracking
    * Payment service: handles payment transactions, including refunds for orders canceled before their drinks are made
    * Order completion service: Manages scheduling of orders and geolocation tracking
* **AI Recommendation Module:** Provides personalized and randomized soda recommendations using AI.  
  * Responsibilities
    * Analyze user preferences and behavior
      * Used to gain insights on popular products and user behavior to determine which products should have extra stock
    * Generate product suggestions based on preferences
      * Using the user's past order history, drink ratings, and favorites, provide recommendations based on products they've used in their drinks
    * Improve recommendations over time as more data is gathered
    * Generate random product suggestions
      * Handles generating new drink configurations based on sodas and add-ins they use the most, as well as some they may have never used so the user can find new favorites
  * Components  
    * Data Analysis Service: Analyzes user data and preferences for insights to help stores operate more efficiently
    * AI Model: Generates recommendations based on past behavior and trends
* **AI Chatbot Module:**
  * Responsibilities
    * Initiate refund process
      * Asks the user if they want a refund if the user's message includes words such as "refund" or "return"
      * Checks whether the order is eligible: refunds are only available for orders whose drinks have not started being made. If the drinks have been made, the chatbot explains that the order cannot be refunded and offers a remake instead
      * Walks user through what is required for a refund to be issued
      * Does not process refunds itself, as this must be approved by a human (the manager)
    * Initiates remake of a drink
      * Asks the user if they want their order remade if the user's message includes words such as "redo", "remade", or "remake"
      * If the user agrees to have it remade at the same location, sends a free remake order to that store and gives the user an estimated ready time
    * Respond to the user's inquiries
      * Responds in under two seconds
  * Components:
    * Chatbot Service: Uses a local language model to respond to the user's prompts in a conversational manner
    * Refund Service: Confirms the order's drinks have not started being made, notifies the manager of the store where the order was placed that the user has requested a refund, then waits for them to approve or deny it
    * Remake Service: Creates a free remake order linked to the original order
* **Machine Maintenance Module:**
  * Responsibilities
    * Repair schedules
      * Handles the storage and retrieval of established machine repair schedules
      * Allows repair schedules to be imported from CSV files
    * Machine status
      * Handles the storage and retrieval of current machine statuses and the last repair/service date
      * Supports the seven machine statuses and enforces their rules:
        * `normal`: Operating with no known issues
        * `repair-start`: Servicing has started and the machine is offline
        * `repair-end`: Repair work is complete and the machine returns to service
        * `warning`: The machine keeps operating up to the maximum permitted warning time, then is automatically shut down until serviced
        * `error`: The machine must be repaired within one week of the status being recorded
        * `out-of-order`: The machine cannot fill orders until it is repaired
        * `schedule-service`: The machine must be serviced within one month of the status being recorded
      * Ensures every machine is serviced at least once within the maximum permitted service interval, regardless of status
    * Scheduled repairs/service notifications
      * Notifies the repair staff on the repair staff dashboard of upcoming and overdue scheduled repairs/service, including `error` and `schedule-service` deadlines and machines nearing the end of their warning time
  * Components
    * Schedule Service: Handles repair schedules
    * Status Service: Handles machine statuses
    * Notification service: Handles alerts and notifications on the repair staff dashboard
* **Supply Forecasting Module:** Forecasts supply usage so logistics managers can plan supply schedules.
  * Responsibilities
    * Supply usage import
      * Allows logistics managers to import a CSV file of supply usage history (store, supply item, date, quantity used)
    * Usage forecasting
      * Fits a seasonal time-series model (such as Prophet or SARIMA) to each store's usage history for each supply item
      * Predicts daily usage of each supply item at each store for the upcoming month
      * Does not use a large language model for forecasting
    * Supply scheduling
      * Shows the forecast on the logistics manager dashboard so the logistics manager can create or update supply schedules for the stores they manage
      * Provides the same forecasts to the Soda Catalog Module's inventory service for store-level low-inventory prediction
  * Components
    * Import service: Validates and stores supply usage CSV files
    * Forecast service: Fits the forecasting model and stores the predictions


## **5\. Data Design**

### **Data Model:**

* **General Conventions**
  * All primary keys are UUIDs rather than auto-incrementing integers, so store nodes never generate conflicting IDs while syncing or operating offline (see Data Access Layer).
  * Every synced entity also stores **updatedAt**, **originNodeId** (the Node, either a store or a supply hub, that made the change), and **version** (a hybrid logical clock timestamp) for synchronization and conflict resolution. These fields are not repeated in each entity below.
  * These tables adhere to First Normal Form (1NF), meaning that each thing is stored as an atomic value rather than as a comma-separated list.
  * In this list of key entities, sections may be labeled as *(S)* or *(C)*, which follow the same conventions as the MoSCoW Analysis in the Requirements Document. They indicate functionality that may be added to the program in the future. The unlabeled tables or fields indicate that they should be implemented now.
  * **Key Entities**
  * **Accounts and Locations**
    * **User:** Represents a person who uses the application with an account, whether a customer or a staff member. General users without an account do not have a User entry. The User entity stores all the necessary information about the user, such as login credentials and profile details.
      * **id:** (Primary Key) A unique identifier for each user.
      * **username:** The user's chosen name for logging in and identification within the app.
      * **email:** The user's email address
        * Encryption: **Yes**, since this is personally-identifiable data
      * **emailHash:** A keyed hash (HMAC-SHA256) of the email address with a unique index, used to look up a user by email at login since the email itself is encrypted.
      * **password:** The user's password, stored securely
        * Hashed: **Yes** (PBKDF2/Argon2), since a database breach would result in every user having their accounts vulnerable
      * **role:** Defines the role of the user (account_user, manager, logistics_manager, repair_staff, admin, super_admin). General users (general_user) order without an account, so they have no User entry.
      * **preferredStoreId:** *(C)* (Foreign Key, nullable) The user's preferred store, used as the default location for their orders.
      * **regionId:** (Foreign Key, nullable) The region a logistics manager is responsible for. Null for other roles.
      * **homeStoreId:** (Foreign Key) The store node that approves actions that must never happen twice for this account, such as spending loyalty points.
      * **tutorialCompleted:** *(S)* Whether the user has completed the current version of the tutorial.
      * **tutorialOptOut:** *(C)* Whether the user has disabled future interface tutorials.
      * **isFrozen:** Whether the user account is frozen by an admin
      * **dateJoined:** A timestamp of the day the user made their account
      * **lastLogin:** A timestamp of when this user last logged into their account
    * **StaffAssignment:** A join table linking staff members (managers, admins, and repair staff) to the stores they are responsible for. This is used to enforce store-level data isolation. The pair (userId, storeId) is unique.
      * **id:** (Primary Key) A unique identifier for each assignment.
      * **userId:** (Foreign Key) Links the assignment to the staff member.
      * **storeId:** (Foreign Key) Links the assignment to the store.
    * **Region:** Represents one of the 7 geographic regions that stores and supply hubs belong to.
      * **id:** (Primary Key) A unique identifier for each region.
      * **name:** The display name of the region.
    * **Store:** Represents a specific store location
      * **id:** (Primary Key) A unique identifier for each store location
      * **name:** The display name of the store
      * **regionId:** (Foreign Key) Links the store to its region.
      * **address:** This store's physical address
      * **latitude / longitude:** The store's coordinates, used for nearby store suggestions and delivery distance calculations.
      * **openingHours:** The store's hours for each day of the week, used to decide whether orders can be started now or only scheduled.
      * **isActive:** Whether the store is currently operating.
    * **SupplyHub:** Represents a regional supply hub that stocks and delivers supplies to stores. A hub must be within 1,000 miles of every store it supplies.
      * **id:** (Primary Key) A unique identifier for each supply hub.
      * **name:** The display name of the supply hub.
      * **regionId:** (Foreign Key, unique) Links the hub to its region. Each region has exactly one hub.
      * **address:** The hub's physical address.
      * **latitude / longitude:** The hub's coordinates, used to enforce the 1,000-mile delivery limit.
    * **Node:** Represents one database node, which is either a store or a supply hub. Every synced row records the node that made the change in its *originNodeId*.
      * **id:** (Primary Key) A unique identifier for each node.
      * **storeId:** (Foreign Key, nullable) The store this node runs at. Null for supply hub nodes.
      * **supplyHubId:** (Foreign Key, nullable) The supply hub this node runs at. Null for store nodes. Exactly one of storeId and supplyHubId is set.
      * **publicKey:** The public key used to check the signature on each batch of changes and each login token (JWT) this node signs. Since this is a public key, it does not need to be encrypted.
      * **keyRevokedAt:** A timestamp of when a super_admin revoked this node's key because the node was lost or hacked. Null if the key is valid.
  * **Drinks and Preferences**
    * **Ingredient:** Represents an ingredient that goes into a drink, such as a soda flavor, syrup, cream, or add-in. Ingredients are shared by all stores; each store's stock of an ingredient is tracked in Inventory.
      * **id**: (Primary Key) A unique identifier for each drink ingredient
      * **name**: The display name of the ingredient (e.g., "Diet Coke", "Vanilla")
      * **category**: The type of ingredient (soda, syrup, cream, or add-in)
      * **unit**: How the ingredient is measured (e.g., tablespoons, cups)
      * **isActive**: Whether this ingredient is currently offered
    * **Preference**: Stores individual drink preferences for each user. The pair (userId, ingredientId) is unique.
      * **id**: (Primary Key) A unique identifier for each preference entry.  
      * **userId**: (Foreign Key) Links the preference to the user who selected it.  
      * **ingredientId**: (Foreign Key) A link to the ingredient the associated user has a preference for (e.g., "Diet Coke", "Vanilla").
      * **preferenceType**: Whether the user likes the ingredient (the AI is more likely to suggest it) or dislikes it (the AI will never suggest it).
    * **Drink:** Represents a drink recipe. This includes set menu drinks, seasonal drinks, and custom drinks created manually or by the AI. Drinks are immutable once they have been ordered; editing a drink creates a new Drink entry so past orders keep their original recipe.
      * **id**: (Primary Key) A unique identifier for each drink
      * **name**: The display name of the drink (e.g., "Dirty Dr Pepper", or a user-chosen name for a custom drink)
      * **source**: How the drink was created (menu, manual, or AI-generated)
      * **createdByUserId**: (Foreign Key, nullable) Links a custom drink to the user who created it. This field is null for menu drinks and for drinks created by general users without an account.
      * **size**: The size of the drink (e.g., small, medium, large), which affects price and loyalty point cost
      * **iceLevel**: The amount of ice in the drink (none, light, medium, or heavy)
      * **basePrice**: The current price of the drink
      * **isSeasonal**: *(C)* Whether this is a seasonal menu drink
      * **availableFrom / availableUntil**: *(C)* The dates a seasonal drink is offered. Null for drinks that are always available.
      * **isActive**: Whether this drink can currently be ordered (e.g., a menu drink may be retired)
      * **createdAt**: A timestamp of when this drink was created
    * **DrinkIngredient:** A join table linking a drink to the ingredients it contains, along with how much of each ingredient is used.
      * **id**: (Primary Key) A unique identifier for each drink-ingredient entry
      * **drinkId**: (Foreign Key) Links this entry to a drink
      * **ingredientId**: (Foreign Key) Links this entry to an ingredient
      * **amount**: The amount of this ingredient used in the drink, measured in the ingredient's unit
    * **FavoriteDrink:** A join table recording which drinks a user has favorited. The pair (userId, drinkId) is unique. Favorites belong to the user, not a store, so they can be ordered at any store that stocks the drink's ingredients.
      * **id**: (Primary Key) A unique identifier for each favorite entry
      * **userId**: (Foreign Key) Links the favorite to the user
      * **drinkId**: (Foreign Key) Links the favorite to the drink
      * **createdAt**: A timestamp of when the drink was favorited
    * **Rating:** Allows users to rate drinks they have ordered
      * **id**: (Primary Key) A unique identifier to each rating.
      * **userId**: (Foreign Key) Links the rating to the user that made it
      * **drinkId**: (Foreign Key) Links the rating to the drink being rated. The pair (userId, drinkId) is unique, so a user can rate each drink at most once.
      * **orderId**: (Foreign Key) Links the rating to the order the drink came from, so only drinks the user has ordered can be rated.
      * **rating**: The rating the user gave the drink (e.g. zero to five stars)
      * **comment**: An optional written review
      * **createdAt**: A timestamp of when the rating was made
    * **SharedDrinkLink** *(C)*: Represents a link a user shares on social media so others can load the drink.
      * **id**: (Primary Key) A unique identifier for each shared link
      * **drinkId**: (Foreign Key) Links the shared link to the drink
      * **sharedByUserId**: (Foreign Key) Links the shared link to the user who shared it
      * **code**: The unique code used in the link
      * **createdAt**: A timestamp of when the link was created
  * **Orders and Payments**
    * **Order:** Represents a purchase made by a user, containing details about the drinks ordered, their status, and pickup information.
      * **id:** (Primary Key) A unique identifier for each order.
      * **userId:** (Foreign Key, nullable) Links the order to the user who placed it. Null for general users ordering without an account.
      * **storeId:** (Foreign Key) Links the order to the store that made it.
      * **status:** The current status of the order (scheduled, waiting to start, in-progress, ready, picked up, thrown out, canceled).
      * **startMethod:** How the order is started (start button, scheduled time, or geolocation).
      * **scheduledReadyTime:** The time the user wants the order ready, if scheduled.
      * **pickupCode:** The code the customer enters at the pickup cooler to collect their order. This is also encoded in the order's QR code.
      * **coolerId:** (Foreign Key, nullable) The pickup cooler the finished order was placed in.
      * **totalPrice:** The total price of the order.
      * **originalOrderId:** (Foreign Key, nullable) If this order is a free remake, links to the original order.
      * **createdAt:** The time when the order was placed.  
      * **startedAt:** The time the store began making the order.
      * **readyAt:** The time the order was placed in a pickup cooler.
      * **pickedUpAt:** The time the customer picked up the order. Together with startedAt and readyAt, this is used for the dashboard's wait time and pickup time statistics.
    * **OrderItem:** Represents a single drink within an order, either a set menu drink or a custom drink.
      * **id:** (Primary Key) A unique identifier for each order item.
      * **orderId:** (Foreign Key) Links this item to its order.
      * **drinkId:** (Foreign Key) Links this item to the drink ordered.
      * **quantity:** How many of this drink were ordered.
      * **unitPrice:** The price of one drink at the time the order was placed.
    * **Payment:** Represents payment transactions associated with orders. It stores information about the payment process and its status.
      * **id:** (Primary Key) A unique identifier for each payment transaction.
      * **orderId:** (Foreign Key) Links the payment to the specific order.
      * **userId:** (Foreign Key, nullable) Links the payment to the user who made it. This may differ from the user who placed the order (e.g., when a bill is split), and is null for general users.
      * **amount:** The total amount paid.
      * **paymentMethod:** How the payment was made (e.g., card or loyalty points).
      * **processorPaymentId:** The ID of the payment in the third-party payment processor (e.g., Stripe). Null for payments made with loyalty points.
      * **paymentStatus:** Indicates whether the payment was queued (made while the store was offline), pending, successful, or failed.
      * **createdAt:** A timestamp for when this order was paid for. If the payment failed for some reason, then the time this order's payment failed.
    * **Refund:** Represents a full or partial refund of a payment. A payment can have multiple refunds. Refunds can only be created for orders whose drinks have not started being made (the order's **startedAt** is null); once a drink has been made, the order cannot be refunded and a remake is offered instead.
      * **id:** (Primary Key) A unique identifier for each refund.
      * **paymentId:** (Foreign Key) Links the refund to the payment being refunded.
      * **amount:** The amount refunded (used for revenue calculations).
      * **status:** The status of the refund (requested, approved, denied, completed).
      * **createdAt:** A timestamp of when the refund was requested.
    * **Revenue:** A derived summary table used for manager dashboards and for keeping historical records. Revenue is calculated from successful payments, minus refunds and store expenses.
      * **id:** (Primary Key) A unique identifier for each revenue entry.
      * **storeId:** (Foreign Key) Links this revenue report to a specific store.
      * **date:** The date for the recorded revenue data. This date is unique for (storeId, date), since the revenue calculation should be a distinct time period for one store (i.e. not overlap).
      * **grossAmount:** The total amount of gross income from successful orders for the date the revenue is calculated
      * **refundAmount:** The total amount of money refunded for the date the revenue is calculated
      * **expenseAmount:** The total store spending (from StoreExpense) for the date the revenue is calculated
      * **netAmount:** The gross amount minus refunds and expenses.
      * **createdAt:** A timestamp indicating when this revenue data was generated
    * **StoreExpense:** Represents money a store spends, such as restocking supplies or machine repairs, so spending can be tracked for each location.
      * **id:** (Primary Key) A unique identifier for each expense.
      * **storeId:** (Foreign Key) Links the expense to the store.
      * **category:** The type of expense (e.g., supplies, repair, other).
      * **amount:** The amount spent.
      * **description:** A short description of the expense.
      * **date:** The date of the expense.
    * **LoyaltyAccount** *(C)*: Represents a user's loyalty program membership. The balance is derived from the user's point transactions.
      * **id:** (Primary Key) A unique identifier for each loyalty account.
      * **userId:** (Foreign Key) Links the loyalty account to the user. Each user has at most one.
      * **level:** The user's current loyalty level.
    * **PointsTransaction** *(C)*: Represents points being earned, spent, or refunded. The account balance is the sum of these entries.
      * **id:** (Primary Key) A unique identifier for each transaction.
      * **loyaltyAccountId:** (Foreign Key) Links the transaction to the loyalty account.
      * **orderId:** (Foreign Key) Links the transaction to the order it came from.
      * **type:** Whether the points were earned, spent, or refunded.
      * **points:** The number of points (positive when earned or refunded, negative when spent).
      * **createdAt:** A timestamp of when the transaction occurred.
  * **Pickup**
    * **PickupCooler:** Represents a pickup cooler at a store where finished orders wait for the customer.
      * **id:** (Primary Key) A unique identifier for each cooler.
      * **storeId:** (Foreign Key) Links the cooler to its store.
      * **status:** Whether the cooler is empty, in use, or out of service.
      * **currentOrderId:** (Foreign Key, nullable) The order currently in the cooler.
      * **occupiedSince:** When the current order was placed in the cooler, used to show how long it has been waiting and to throw out old orders.
    * **QRCode:** Represents QR codes used in stores for opening the fridges so the user can get their order. The QR code encodes the order's pickup code.
      * **id:** (Primary Key) A unique identifier for each QR code entry.
      * **orderId:** (Foreign Key) Links the QR code to a specific order that contains soda.
      * **qrCodeData:** The data or link that the QR code contains (e.g., a link to open the fridge).
      * **usedAt:** A timestamp for when the QR code is used to access the fridge, if it is used.
      * **expirationTime:** The time when the QR code expires and is no longer usable.  
  * **Inventory and Supply**
    * **Inventory:** Represents a store's or supply hub's stock of one ingredient. Tracks the quantity and threshold levels for restocking. Each inventory entry belongs to either a store or a supply hub, but not both. The pairs (storeId, ingredientId) and (supplyHubId, ingredientId) are unique.
      * **id:** (Primary Key) A unique identifier for each inventory item.
      * **ingredientId:** (Foreign Key) Links the inventory to the ingredient being stocked.
      * **storeId:** (Foreign Key, nullable) Links the inventory to a specific store
      * **supplyHubId:** (Foreign Key, nullable) Links the inventory to a specific supply hub
      * **quantity:** The current amount of the item in stock, derived from InventoryUsage entries
      * **thresholdLevel:** The minimum quantity before a restock notification is triggered.
      * **lastUpdated:** The date and time when the inventory was last updated.
    * **InventoryUsage:** A log of every change to an inventory item. This history is used by the supply forecasting model to estimate usage rates and predict when stock will run low, and it allows inventory changes from multiple nodes to merge correctly.
      * **id:** (Primary Key) A unique identifier for each usage entry.
      * **inventoryId:** (Foreign Key) Links the entry to the inventory item.
      * **orderId:** (Foreign Key, nullable) The order that used the stock, if any.
      * **changeAmount:** The change in quantity (negative for usage, positive for restocks).
      * **reason:** Why the quantity changed (order, restock, waste, or correction).
      * **createdAt:** A timestamp of when the change occurred.
    * **Shipment:** Represents a delivery of supplies from a supply hub to a store, managed by logistics managers.
      * **id:** (Primary Key) A unique identifier for each shipment.
      * **supplyHubId:** (Foreign Key) The hub the shipment is sent from.
      * **storeId:** (Foreign Key) The store the shipment is sent to.
      * **status:** The status of the shipment (planned, in transit, delivered, canceled).
      * **scheduledDate:** The date the shipment is scheduled to arrive.
      * **deliveredAt:** A timestamp of when the shipment was delivered.
    * **ShipmentItem:** Represents one ingredient within a shipment.
      * **id:** (Primary Key) A unique identifier for each shipment item.
      * **shipmentId:** (Foreign Key) Links the item to its shipment.
      * **ingredientId:** (Foreign Key) Links the item to the ingredient being shipped.
      * **quantity:** The amount being shipped.
    * **SupplyForecast:** Represents the forecast usage of one ingredient at one store on one day, produced by the seasonal time-series model. The triple (storeId, ingredientId, date) is unique for each forecast run.
      * **id:** (Primary Key) A unique identifier for each forecast entry.
      * **storeId:** (Foreign Key) The store the forecast is for.
      * **ingredientId:** (Foreign Key) The ingredient being forecast.
      * **csvImportId:** (Foreign Key, nullable) The supply usage import the forecast was built from, if any.
      * **date:** The day being forecast.
      * **predictedQuantity:** The predicted amount used that day.
      * **lowerBound / upperBound:** The forecast's uncertainty interval.
      * **modelType:** The model that produced the forecast (e.g., Prophet or SARIMA).
      * **createdAt:** A timestamp of when the forecast was generated.
    * **SupplySchedule:** Represents a recurring supply plan for a store, created or updated by logistics managers based on the supply usage forecast.
      * **id:** (Primary Key) A unique identifier for each supply schedule.
      * **supplyHubId:** (Foreign Key) The hub supplying the store.
      * **storeId:** (Foreign Key) The store being supplied.
      * **ingredientId:** (Foreign Key) The ingredient being supplied.
      * **quantity:** The amount delivered each time.
      * **frequency:** How often the delivery occurs (e.g., weekly).
      * **createdByUserId:** (Foreign Key) The logistics manager who created the schedule.
  * **Machines and Maintenance**
    * **Machine:** Represents an automated drink-making machine at a store.
      * **id:** (Primary Key) A unique identifier for each machine.
      * **storeId:** (Foreign Key) Links the machine to its store.
      * **machineType:** The type of machine.
      * **status:** The machine's current status (normal, repair-start, repair-end, warning, error, out-of-order, or schedule-service).
      * **statusRecordedAt:** A timestamp of when the current status was recorded.
      * **isShutDown:** Whether the machine has been automatically shut down (e.g., after its warning time ran out) and cannot fill orders.
      * **serviceDueBy:** The deadline for the next repair or service, set from the status (one week after an `error`, one month after a `schedule-service`) or from the maximum service interval, whichever comes first.
      * **lastServicedAt:** A timestamp of when the machine was last serviced, used to enforce the maximum service interval.
      * **operationalSince:** The date the machine began being operational.
      * **warningStartedAt:** When the machine entered warning status. Null if it is not in warning.
      * **maxWarningDuration:** The maximum time the machine may run in warning status before it is automatically shut down. The exact value is still pending customer confirmation.
      * **maxServiceInterval:** The maximum time allowed between service visits, regardless of status. The exact value is still pending customer confirmation.
    * **MaintenanceSchedule:** Represents a scheduled repair or maintenance visit for a machine. These can be imported from CSV files.
      * **id:** (Primary Key) A unique identifier for each maintenance entry.
      * **machineId:** (Foreign Key) Links the entry to the machine being serviced.
      * **assignedToUserId:** (Foreign Key) The repair staff member assigned to the visit.
      * **scheduledDate:** The date the visit is scheduled for.
      * **completedAt:** A timestamp of when the work was completed. Null if not yet done.
      * **notes:** Notes about the work performed.
    * **MachineStatusLog:** A history of every status change for a machine. Rows are only ever added, never edited, so a changed status cannot hide a missed `error` or `schedule-service` deadline.
      * **id:** (Primary Key) A unique identifier for each log entry.
      * **machineId:** (Foreign Key) Links the entry to the machine.
      * **previousStatus:** The machine's status before the change.
      * **newStatus:** The machine's status after the change.
      * **changedByUserId:** (Foreign Key, nullable) The repair staff member who changed the status. Null when the machine reported the status itself.
      * **source:** Where the change came from (machine, repair staff, CSV import, or automatic shutdown).
      * **csvImportId:** (Foreign Key, nullable) The maintenance CSV import the change came from, if any.
      * **createdAt:** A timestamp of when the status changed.
  * **Support and Notifications**
    * **SupportTicket:** Represents a customer complaint or support request, whether opened through the AI help bot or from a low rating. Managers can view tickets for their store.
      * **id:** (Primary Key) A unique identifier for each ticket.
      * **userId:** (Foreign Key, nullable) The user who opened the ticket.
      * **storeId:** (Foreign Key, nullable) The store the issue relates to.
      * **orderId:** (Foreign Key, nullable) The order the issue relates to.
      * **ratingId:** (Foreign Key, nullable) The low rating that triggered the ticket, if any.
      * **type:** The type of request (e.g., complaint, refund request, remake request).
      * **status:** The ticket's status (open, escalated to a human, resolved).
      * **resolvedByUserId:** (Foreign Key, nullable) The staff member who resolved the ticket.
      * **createdAt:** A timestamp of when the ticket was opened.
    * **ChatMessage:** Represents a single message in a support conversation between a user and the AI help bot or a human.
      * **id:** (Primary Key) A unique identifier for each message.
      * **ticketId:** (Foreign Key) Links the message to its support ticket.
      * **sender:** Who sent the message (user, AI, or staff).
      * **message:** The content of the message.
      * **createdAt:** A timestamp of when the message was sent.
    * **Appeal:** Represents a request from an admin to a super admin for an action outside the admin's authority, such as an action on a logistics manager's account.
      * **id:** (Primary Key) A unique identifier for each appeal.
      * **submittedByUserId:** (Foreign Key) The admin who submitted the appeal.
      * **storeId:** (Foreign Key) The admin's store.
      * **targetUserId:** (Foreign Key, nullable) The account the appeal is about, if any.
      * **requestedAction:** The action the admin wants taken (e.g., freeze account, change role).
      * **reason:** The admin's explanation for the request.
      * **status:** The status of the appeal (open, approved, denied).
      * **reviewedByUserId:** (Foreign Key, nullable) The super admin who reviewed the appeal.
      * **reviewNotes:** The super admin's response.
      * **createdAt:** A timestamp of when the appeal was submitted.
      * **resolvedAt:** A timestamp of when the appeal was approved or denied.
    * **Notification:** Represents notifications sent to users, informing them of order status updates, inventory issues, machine warnings, or other important messages.  
      * **id:** (Primary Key) A unique identifier for each notification.  
      * **userId:** (Foreign Key) Links the notification to the specific user.  
      * **storeId:** (Foreign Key, nullable) The store the notification relates to, for store alerts sent to managers.
      * **orderId:** (Foreign Key, nullable) The order the notification relates to.
      * **inventoryId:** (Foreign Key, nullable) The inventory item the notification relates to (e.g., low stock).
      * **machineId:** (Foreign Key, nullable) The machine the notification relates to (e.g., machine warning).
      * **message:** The content of the notification.  
      * **type:** The type of notification (e.g., order update, pickup reminder, low stock, machine warning, promotional message).
      * **qrCodeId:** (Foreign Key) Links this notification to a QR code. This field may be null if there is no QR code associated with this notification. 
      * **isRead:** Whether the user has read the notification.
      * **timestamp:** The time when the notification was sent.  
  * **System**
    * **CSVImport:** Represents an uploaded CSV file of machine maintenance records or supply usage data.
      * **id:** (Primary Key) A unique identifier for each import.
      * **uploadedByUserId:** (Foreign Key) The repair staff member or logistics manager who uploaded the file.
      * **importType:** The kind of data in the file (maintenance records or supply usage). Supply usage files contain the store, supply item, date, and quantity used.
      * **status:** The result of the import (validating, succeeded, or failed).
      * **errors:** The line-by-line validation errors (line number, field, and message), if any.
      * **createdAt:** A timestamp of when the file was uploaded.
    * **AuditLog:** A record of sensitive actions, such as account changes, permission changes, refund approvals, supply requests, and store key revocations. Rows are only ever added, never edited. Machine status changes are logged in MachineStatusLog instead.
      * **id:** (Primary Key) A unique identifier for each log entry.
      * **userId:** (Foreign Key, nullable) The user who performed the action. Null for actions taken automatically by the system.
      * **storeId:** (Foreign Key, nullable) The store node where the action happened.
      * **action:** The kind of action (e.g., account frozen, role changed, refund approved, supply request created, store key revoked).
      * **entityType:** The type of entity the action affected (e.g., User, Refund, Shipment).
      * **entityId:** The ID of the entity the action affected.
      * **details:** The values before and after the change, if any.
      * **createdAt:** A timestamp of when the action happened.
    * **SyncOutbox:** Stores changes waiting to be sent to other nodes. A row is written in the same transaction as the change it describes (see Data Access Layer). This entity is not synced.
      * **id:** (Primary Key) A unique identifier for each outbox entry.
      * **sequence:** The order in which entries were added to this node's outbox. Each peer's progress is tracked by this number.
      * **entityType:** The type of entity that changed (e.g., Order, Preference).
      * **entityId:** The ID of the entity that changed.
      * **operation:** The kind of change (create, update, or delete).
      * **payload:** The changed data.
      * **version:** The hybrid logical clock timestamp of the change.
      * **originNodeId:** (Foreign Key) The node that made the change. This is the local node, or another node when a relay node passes the change on to another region.
      * **createdAt:** A timestamp of when the entry was added.
    * **SyncTombstone:** Records rows that were deleted, so a late change to a deleted row does not bring it back. This entity is not synced.
      * **id:** (Primary Key) A unique identifier for each tombstone.
      * **entityType:** The type of entity that was deleted.
      * **entityId:** The ID of the entity that was deleted. The pair (entityType, entityId) is unique.
      * **version:** The hybrid logical clock timestamp of the delete.
      * **deletedAt:** A timestamp of when the row was deleted on this node.
    * **SyncPeerState:** Tracks how far each peer has gotten in this node's outbox. Each change goes to several peers, so one sent timestamp per change is not enough. This entity is not synced.
      * **id:** (Primary Key) A unique identifier for each entry.
      * **peerNodeId:** (Foreign Key, unique) The peer node.
      * **lastAckedSequence:** The highest outbox sequence the peer has confirmed receiving.
      * **lastContactAt:** A timestamp of when the peer was last reached. Null if it has never been reached.
* **Relationships**  
  * **Accounts and Locations**
    * **Region to Store:** One-to-Many (A region contains many stores; each store is in one region.)
    * **Region to SupplyHub:** One-to-One (Each region has exactly one supply hub.)
    * **Store to Node:** One-to-One (Each store runs one database node.)
    * **SupplyHub to Node:** One-to-One (Each supply hub runs one database node.)
    * **Region to User:** One-to-Many (A logistics manager is responsible for one region.)
    * **User to Store:** Many-to-Many through StaffAssignment (A staff member can be assigned to multiple stores, and a store can have multiple staff members.)
    * **Store to User:** One-to-Many (A store can be the preferred store or home store of many users.)
  * **Drinks and Preferences**
    * **User to Preference:** One-to-Many (Each user can have multiple preferences, and each preference is a unique value for that user).
    * **Ingredient to Preference:** One-to-Many (One ingredient may be the preference of multiple users).
    * **User to Drink:** One-to-Many (A user can create multiple custom drinks; set menu drinks have no creator.)
    * **User to Drink:** Many-to-Many through FavoriteDrink (A user can favorite many drinks, and a drink can be favorited by many users.)
    * **Drink to Ingredient:** Many-to-Many through DrinkIngredient (A drink contains multiple ingredients, and one ingredient may be part of many drinks.)
    * **User to Rating:** One-to-Many (A user can have multiple ratings, one for each drink)
    * **Drink to Rating:** One-to-Many (A drink can be rated by many users.)
    * **Drink to SharedDrinkLink:** One-to-Many (A drink can be shared many times.)
  * **Orders and Payments**
    * **User to Order:** One-to-Many (A user can place multiple orders; general users' orders have no user.)
    * **Store to Order:** One-to-Many (A store fulfills many orders.)
    * **Order to OrderItem:** One-to-Many (An order can include multiple drinks, and each order item belongs to exactly one order)
    * **Drink to OrderItem:** One-to-Many (A drink can be ordered many times; each order item is exactly one drink.)
    * **Order to Order:** One-to-Zero-Or-One (A remake order links back to the original order.)
    * **Order to Payment:** One-to-Many (An order may have multiple payments. For example, if a bill is split between two cards, or between a card and loyalty points).
    * **User to Payment:** One-to-Many (A user can pay multiple times for different orders)
    * **Payment to Refund:** One-to-Many (A payment can be refunded in several partial refunds.)
    * **Store to Revenue:** One-to-Many (A store has one revenue entry per day.)
    * **Store to StoreExpense:** One-to-Many (A store has many expenses.)
    * **User to LoyaltyAccount:** One-to-Zero-Or-One (A user has at most one loyalty account.)
    * **LoyaltyAccount to PointsTransaction:** One-to-Many (A loyalty account has many point transactions.)
  * **Pickup**
    * **Store to PickupCooler:** One-to-Many (A store has multiple pickup coolers.)
    * **PickupCooler to Order:** One-to-Many (A cooler holds many orders over time, but at most one at a time.)
    * **Order to QRCode:** One-to-One (A QR code is generated for an order.)
  * **Inventory and Supply**
    * **Ingredient to Inventory:** One-to-Many (An ingredient is stocked at many stores and supply hubs; each inventory entry is one ingredient at one location.)
    * **Store to Inventory:** One-to-Many (A store stocks many ingredients.)
    * **SupplyHub to Inventory:** One-to-Many (A supply hub stocks many ingredients.)
    * **Inventory to InventoryUsage:** One-to-Many (An inventory item has many usage and restock entries.)
    * **SupplyHub to Shipment:** One-to-Many (A hub sends many shipments.)
    * **Store to Shipment:** One-to-Many (A store receives many shipments.)
    * **Shipment to ShipmentItem:** One-to-Many (A shipment contains multiple ingredients.)
    * **Store to SupplyForecast:** One-to-Many (A store has a forecast for each ingredient and day.)
    * **Ingredient to SupplyForecast:** One-to-Many (An ingredient is forecast at many stores.)
    * **CSVImport to SupplyForecast:** One-to-Many (One supply usage import can produce many forecast entries.)
    * **Store to SupplySchedule:** One-to-Many (A store can have supply schedules for many ingredients.)
  * **Machines and Maintenance**
    * **Store to Machine:** One-to-Many (A store has multiple machines.)
    * **Machine to MaintenanceSchedule:** One-to-Many (A machine has many maintenance visits over time.)
    * **User to MaintenanceSchedule:** One-to-Many (A repair staff member is assigned many maintenance visits.)
    * **Machine to MachineStatusLog:** One-to-Many (A machine has many status changes over time.)
    * **User to MachineStatusLog:** One-to-Many (A repair staff member can make many status changes.)
  * **Support and Notifications**
    * **User to SupportTicket:** One-to-Many (A user can open many support tickets.)
    * **Store to SupportTicket:** One-to-Many (A store can have many complaints.)
    * **SupportTicket to ChatMessage:** One-to-Many (A ticket contains a conversation of many messages.)
    * **Rating to SupportTicket:** One-to-Zero-Or-One (A low rating may open a support ticket.)
    * **User to Appeal:** One-to-Many (An admin can submit many appeals, and a super admin can review many appeals.)
    * **User to Notification:** One-to-Many (A user can receive multiple notifications.) 
    * **Notification to QRCode:** One-to-Zero-Or-One (The QR code is sent to the user as a notification, but not all notifications have a QR code associated with them.)
  * **System**
    * **User to CSVImport:** One-to-Many (A repair staff member or logistics manager can upload many CSV files.)
    * **User to AuditLog:** One-to-Many (A user can perform many logged actions.)
    * **Node to SyncOutbox:** One-to-Many (A node made many of the changes waiting in an outbox.)
    * **Node to SyncPeerState:** One-to-Zero-Or-One (Each peer has at most one progress entry on a given node.)

### **Database Design:**

* **Relational Database (PostgreSQL):** Well-suited for managing complex relationships and ensuring transactional integrity. PostgreSQL is mature, open-source, reliable, and robust. 
* **Relationships in PostgreSQL:**  
  * Defined through Foreign Keys and Many-to-Many relationships in Django models. Django automatically handles join tables for Many-to-Many relationships.
* **Indexes**  
  * Django creates indexes on primary keys and foreign keys by default. You can create additional indexes using the db\_index=True option in model fields or Meta class options for performance optimization.

### **Data Access Layer:**

* In Django, the data access layer is primarily handled through the ORM, which abstracts SQL queries into Python code.
* **Data Distribution:** To meet the decentralization, peer-to-peer synchronization, offline autonomy, and no-central-lock requirements, there is no central CodePop database. Every store runs its own PostgreSQL node, and data is split into three tiers based on who owns and writes it.
  * **Global Data:** User, Preference, Drink, DrinkIngredient, FavoriteDrink, Rating, Ingredient, Appeal, and loyalty data. This data is small and read everywhere, so every store node holds a full copy of it. A user can therefore be recognized at any store nationwide, even while that store is offline.
  * **Store-Local Data:** Inventory, Order, OrderItem, Machine, MachineStatusLog, PickupCooler, QRCode, AuditLog, and inventory usage records. This data is written frequently and mostly used by one store. The store's own node is the authoritative copy, and it is also copied to at least two peer stores in its region for backup.
  * **Regional Data:** Supply hub inventory, shipments, supply forecasts, and supply schedules. This data is stored on supply hub nodes and shared with the stores in that hub's region.
  * Because each node holds both global and local tables in one database, Django uses a single local database per node. A sync app applies incoming changes from peers.
  * External services such as Stripe and the AI services are third-party integrations, not a central CodePop database, and do not conflict with this requirement.
* **Synchronization:**
  * **Outbox Table:** Every write to synced data also inserts a row into a *SyncOutbox* table within the same transaction. A background worker (e.g., Celery) sends outbox rows to other nodes, and a *SyncPeerState* table records how far each peer has gotten. An outbox row is deleted once every peer it is meant for has confirmed receiving it.
  * **Gossip Propagation:** Within a region, stores send updates directly to every peer store, meeting the 5-second regional sync target. Between regions, a few designated relay nodes in each region (e.g., the regional supply hubs) pass global changes on to other regions. Cross-region propagation may take longer, which is acceptable for global data such as profile edits.
  * **Identifiers:** All synced tables use UUID primary keys instead of auto-incrementing IDs, so nodes never generate conflicting IDs.
  * **Versioning:** Each change carries a hybrid logical clock timestamp (a clock that stays consistent even when nodes' system clocks disagree) and its *originNodeId*, so any node can apply changes in a consistent order even if they arrive late or more than once. If two changes have the same timestamp, the one with the larger *originNodeId* wins.
  * **Deletes:** When a row is deleted, each node keeps a record of it (a tombstone) in a *SyncTombstone* table. A late change to that row with an older timestamp is ignored, so a deleted row is never brought back by an update that arrives after the delete.
  * **Conflict Resolution:** No conflict rule requires a lock.
    * Preferences and favorites are stored as add/remove sets (set CRDTs) that merge cleanly, so changes made at two stores at the same time are both kept.
    * Single-value fields (e.g., email, preferred store, drink name) use last-write-wins based on the hybrid logical clock timestamp.
    * Inventory quantities and loyalty point balances are derived from logged changes (counter CRDTs) rather than overwritten, so changes from multiple nodes merge correctly.
    * Orders, machines, and coolers are only written by the store that owns them, so no conflicts can occur.
    * Actions that must never happen twice, such as spending loyalty points, are approved by the account's home store. If the home store is offline, redeeming points is temporarily unavailable, while earning points still works.
  * **Consistency Trade-Off:** Global data is eventually consistent. A change made in one region may take from a few seconds to a few minutes to appear everywhere.
* **Offline Operation:**
  * During a network outage, a store continues taking and fulfilling orders using its own node, which already holds all global data.
  * Because a payment must be confirmed before a drink is made, card payments made while the store is offline are queued, and the drink is not started until the payment is confirmed.
  * When the network is restored, the store sends its pending outbox rows and receives any changes it missed from its peers.
* **Cross-Store Reporting:** Views that span multiple stores, such as a logistics manager's regional dashboard or a super admin's nationwide revenue, send the query to each relevant store node and combine the results. Daily Revenue rows are already per store, which keeps these queries inexpensive.
* **Data Access Patterns:**   
  * **ORM Queries**: Django’s ORM allows you to perform CRUD operations (Create, Read, Update, Delete) directly through model methods. For instance 
    * *Order.objects.create(user=user, status='Pending', ...)*  
    * *Order.objects.filter(user=user).order\_by('-created\_at')*  
  * **Raw SQL Queries:** Django allows executing raw SQL if needed using *Model.objects.raw()* or *connection.cursor()*. This is useful for complex queries or optimizations.
  * **Transactions:** Django provides transaction management via *transaction.atomic()*, ensuring that operations like placing an order and processing a payment are treated as a single transaction.
  * **Caching:** Use Django's caching framework with with a system such as Redis on each node for frequently read data (e.g., drink menus, ingredients, user preferences). Cache entries are cleared whenever a sync update changes the underlying data.
* **CSV Imports:**
  * Imports run in two passes. The first pass parses and validates every row without writing anything, collecting errors as line number, field, and message. Validation uses the same Django Forms or DRF serializers as the API (e.g., machine status codes, date formats, address formats).
  * If there are no errors, the second pass writes all rows inside *transaction.atomic()* using *bulk\_create* to stay within the 2-second limit for 10,000 records.
  * If any row fails validation, nothing is saved. The errors are stored with the import record and shown to the user, so existing data is never corrupted.
* **Migration Management:**  
  * Django handles database migrations through the makemigrations and migrate commands. This keeps the database schema in sync with your models. Migrations are rolled out to every store and supply hub node, and must stay backward compatible so nodes on different versions can keep syncing during a rollout.
* **Data Encryption:**  
  * Django automatically hashes passwords using PBKDF2 by default, and you can enhance this with Argon2 or bcrypt.
  * Sensitive data fields use Django-encrypted-fields or custom encryption methods.
  * Because the email is encrypted but used to log in, an *emailHash* column (HMAC-SHA256 with a server-side key) with a unique index is used to look up users by email.
* **Location Data:**
  * Live user location is not stored long-term. It is kept in memory, or in a system such as Redis with a short expiration while an order is active, and is used only to suggest stores and decide when to start making a drink.
  * Only what the business needs is saved (e.g., that an order was started by geolocation), not the path the user traveled.
  * Any stored location (e.g., a last-known location for store suggestions) is encrypted at the field level and deleted after a set retention period (e.g., 24 hours after pickup).
* **Access Control:**  
  * Implement Django's built-in permissions and groups to enforce role-based access control.
  * Use Django's middleware and decorators (@login\_required, @permission\_required) to secure views.
  * **Decentralized Authentication:** Password hashes are part of the replicated global data, so any store node can verify a login. Login tokens (JWTs) are signed with the private key of the node that issues them, and the token names that node. Every node already holds each node's public key, so a token issued by one store is accepted at any other, and revoking a node's key also invalidates every token it issued.
  * **Store-Level Data Isolation:** Django permissions control which actions a role can take but not which rows it can see, so each user is also linked to the stores or region they cover (e.g., a *StaffAssignment(userId, storeId)* table and a *regionId* for logistics managers).
    * A scoped model manager (e.g., *Order.objects.for\_user(request.user)*) filters data by the user's allowed stores. Managers and admins see only their store; logistics managers see the stores in their region; repair staff see the stores they are assigned to; super admins see all stores.
    * This filter is enforced once in a shared DRF base viewset (*get\_queryset()*) and an object-level permission class, so individual views cannot skip it.
    * Optionally, PostgreSQL Row-Level Security can be enabled on the most sensitive tables (e.g., payments and users) as a second layer of protection.
    * Tests verify that requesting another store's data returns a 403 or 404 error.
* **Backup and Recovery:**  
  * Each store's local data is copied to at least two peer stores in its region, and global data is held by every node. If a store's database is lost, it is rebuilt from its peers.
  * Each node also takes regular backups using tools like pg\_dump. Automate this process with cron jobs or Django management commands.
  * Test recovery procedures to ensure data can be restored effectively.

## **6\. Integration Points (External Interfaces)**

* **External Systems and APIs:**
  * **Payment System:** Stripe  
    
Purpose:

  - Handles payments either on a separate, pre-built linked page or an in-built one

  - Provides versatility, enabling payments with most cards and Google/Apple wallet

  - Handles payment fraud and security 

  - Chosen for ease of implementation, security, and access to all features for free.

  - Charges a processing fee as part of the amount of money collected on an order. Since we are not selling any sodas as students, this is irrelevant.

  Inputs:

  - Payment info
  
  Outputs:

  - Payment confirmation

    * **Geolocation:** Mapbox 

Purpose:

  - API for map and navigation, needed for geolocation features

  - Aware of traffic, useful for geolocation-based freshly-made drinks.

  - Free tier should enable the functionality we need for geolocation-based drink readiness.

  - Chosen for API specifically made to handle getting drivers to our locations, which is a necessary part of the company.

  - Possible applications for assisting resupply manager in their duties.

  Inputs: 

  - Position of user
  
  Outputs: 

  - Time to reach a CodePop store
    
    * **AI Chatbot:** DialoGPT from huggingface.co  

Purpose:

  - Pre-trained, conversational response model (Needed for helper chatbot / feedback intake)

  - Huggingface offers a library to make implementation of the model easier.

  - Should be sufficient for AI creation of randomized drinks (requirements specify that an AI MUST create the 'random' drinks.)

  - (Appears to be considered inferior to a different, similar model, Godel. While Dialo should be more than enough for our purposes, this deserves a mention)

  - Chosen for its suitability to the tasks at hand, it's free, and easy to implement.

Inputs:

  - User queries

  - Prompt to suggest a dirty soda 

Outputs:

  - Answer to query

  - A suggested dirty soda


* **Notifications**:

    * **Push:**  Firebase

Purpose:

  - Features cloud based notifications (needed for push notifications)
  
  - Features in-app targeted notifications (useful for app tutorial)
  
  - Provides authorization for close-to-backend users like managers and admins (useful for permission management)
  
  - Chosen for clear utility in terms of app-based notification support
  
Inputs:
  
  - Customer phone number 
  
  - Group to receive notification (can be a 1-1 identifier, or all who have opted into "notify me about promotions," etc.) 
  
  - Message contents

Outputs:

  - Notification to mobile users of CodePop app    
  

    * **Email**: Django  

Purpose:

  - Django features both an email module and some quick wrappers for basic functions like sending an email. 
  
  - Needed for customers who order without a phone number.
  
  - Uses SMTP or ESMTP email protocols, enabling emails for all sorts of devices. 
  
  - Chosen for ease of setup and use. Should be sufficient for notification purposes. 
  
  - Sends normal emails, could be used for features like automatic alerts for managers or repair staff.
  
  Inputs:
  
  - Target (customer) email address
  
  - Body of message
  
  - Subject of message
  
  Outputs: 
  
  - SMTP email to target
      

## **7\. User Interface (UI) Design Overview**

* **UI/UX Principles**: High-level UI/UX principles (e.g., responsiveness, accessibility).  
- Each page shall have an equal style and design language to improve readability
- The intention is to have the new pages be highly responsive
- For the redesign, the goal is to not deviate too far from the original design because of consideration of user frustration.
  - Ideally we don't move things for no reason
- Each page should be accessible to screen readers
- Each page should be high contrast for people with poor eyesight
- Each page should be responsive to screen size (Including horizontal for android)
    
* **Design Language**: Baseline information for the design of the app  
  * Color way  
    - Background/Accent Text: #FFFFFF
    - Background Accent: #F7F7F7
    - Text/Icons: #000000
    - Accent: #F7A1FF
  * Style Guide  
    - Buttons have significant padding and all buttons use accent color for text and accent color for button
    - Navigation buttons only show accent color on selected navigation
    - All elements that float and move shall have box shadow below it

* **Navigation Flow And Contents**: Overview of how users will navigate the app.   
  * Pages:
    - Nav Bar:
      - Home button -> Home page
      - Drink creator button -> Drink creator page
      - Cart button -> Cart page
      - AI Chat button -> AI Chat page
      - Admin dashboard button (Only admins) -> Admin dashboard page
      - Repair Schedule button (Only repair staff) -> Repair schedule page
      - Supply dashboard button (Only logistics managers) -> Supply dashboard page
      - Super admin dashboard button (Only super admins) -> Super admin dashboard page
    - Home Page:
      - Logo
      - Account Header -> Account page
      - Popular drink carousel -> drink creator/cart
      - Generate drink button -> drink creator
    - Sign in Page:
      - Logo
      - Text entry for username and password
      - Login button
      - "No account? Sign up" button -> sign up page
    - Sign up Page:
      - Logo
      - name, username, password, password again text input
      - Sign up button
    - Account page:
      - Saved drinks
      - Update favorites button
        - Choose favorites for drinks and ingredients
      - Settings (geolocation/push notifications/etc)
    - Cart Page:
      - List of current drinks
        - Shows all ingredients 
        - Shows cost
        - Shows picture
      - Sub total text
      - Checkout button -> Checkout page
    - Checkout page
      - Sub total
      - Tax
      - Payment button (Google Pay, type in credit card)
      - Choose location (with or without geo location)
    - Confirmation page
      - Thanks for purchasing!
      - Estimated pick up time
      - Location
      - Close button
    - Drink design page
      - Mostly unchanged other than styling
      - Add-ins: searching, adding, removing
      - Add to cart button -> cart page
    - Admin Dashboard
      - Revenue, inventory, etc report for own store same as manager
      - Admin stuff for specific store, create store accounts etc
      - Does not show multiple stores information
    - Super admin Dashboard
      - Shows list of stores
      - when clicked, shows admin dashboard for each store, can go back and choose different store
    - Repair schedule dashboard
      - Table of priority repairs to be done and where
        - Links to more detailed information 
      - Button to show all stores machine statuses
    - Supply dashboard
      - Shows all supply hubs and all store inventories in a pleasing way
      - Auto route button
      - Manual routing of supplies (pick one store or supply to send to another store)
      - Import supply usage CSV button
      - Forecast view showing each store's predicted usage of each supply item for the upcoming month
      - Create/update supply schedule from the forecast
  

* **Mockups**: Wireframes of each page (some are full mockups) **Any gray boxes mean its not styled yet**
**Navigation**

<img src="misc/image.png" alt="Navigation bar" width="300">

**Home Page**

<img src="misc/image-1.png" alt="Home page" width="300">

**Login Page**

<img src="misc/image-2.png" alt="Login page" width="300">

**Signup Page**

<img src="misc/image-3.png" alt="Signup page" width="300">

**Account Page**

<img src="misc/image-4.png" alt="Account page" width="300">

**Cart Page**

<img src="misc/image-5.png" alt="Cart page" width="300">

**Checkout Page**

<img src="misc/image-6.png" alt="Checkout page" width="300">

**Confirmation Page**

<img src="misc/image-7.png" alt="Confirmation page" width="300">

**Drink Design Page:** Same as before but with new styling.

**Admin Dashboard:** Same as before but with new styling.

**Super Admin Dashboard**

<img src="misc/image-8.png" alt="Super admin dashboard" width="300">

**Repair Schedule Dashboard**

<img src="misc/image-9.png" alt="Repair schedule dashboard" width="300">

## **8\. Input and Output (I/O)**

* Input  
  * User Information  
    * Username  
    * Email  
    * Password  
    * Preferences  
    * Payment Method  
    * Customer Complaints  
  * Geolocation (MapBox)  
    * How close the user is to a store location  
    * If user does not consent to geolocation, an “I’m ready” button or a set time will be input by the user instead  
  * Stripe  
    * User's payment information 
  * AI  
    * Users provide feedback to the AI chatbot.
    * Users may ask the AI for a randomized drink.
    * User ratings used to train the AI as to what flavors/drinks are more popular
  * Navigational Input  
    * User will use buttons, drop-down menus, etc. to navigate through the app/website
  * Supply Usage CSV
    * Logistics managers import a CSV file of supply usage history (store, supply item, date, quantity used).
  * Supply Requests
    * Store managers can send supply requests to nearby supply hub as supplies get low.
    * Supply levels can be changed manually or have status requested by logistics managers to keep stock levels accurate.
  * Machine Status
    * Machines report one of seven statuses: normal, repair-start, repair-end, warning, error, out-of-order, and schedule-service.
    * Machine status can be manually changed by repair staff if unforeseen failures occur.
    * Repair staff, admins, managers can request machine status at any time to judge if the machines are being properly upkept.
    
  

* Output  
  * Notifications(Firebase/Django)
    * User will get notifications either through email (sign up confirmation) or by push notification (drink-is-ready indicator, event notifications \[ex. Birthday, holiday, change to seasonal menu\], etc.)  
  * Geolocation (MapBox)  
    * Predicts time until user reaches a CodePop store.
  * Stripe  
    * Send user confirmation that a purchase has been made.
  * AI(DialoGPT)
    * Responds to user feedback and offers to start a refund (only for orders whose drinks have not started being made) or a remake.
    * Creates a drink suggestion for the user
  * UI Output  
    * User navigation input will bring them to different screens/sections of the app that will be shown visually to the user.
  * Supply Forecast
    * Forecast daily usage of each supply item at each store for the upcoming month, shown on the logistics manager dashboard and used for low-inventory warnings.
  * Store Information  
    * API may be used to show the manager graphs of the store’s revenue, stock, etc.
    * Reports are sent automatically when machine status is low or stock of an ingredient is low to the manager.
 

## **9\. Security and Privacy**

* **Authentication and Authorization**: Description of user roles and permission management.  
  *   Roles and scope: Every role has a scope: one store, one region or the whole country. The server checks both the role and the scope on every request, not just the login. The app never decides what a user is allowed to see.
 
 | Role | Scope | Can do | Cannot do |
|---|---|---|---|
| general_user | None (no account) | Browse the menu, order and pay as a guest | Save preferences, earn points |
| account_user | Own account, at any store | Orders, favorites, preferences, points, ratings | See anyone else's data |
| manager | One store | Revenue, inventory and machine status for their own store, supply requests for it | See other stores, create accounts |
| logistics_manager | One region | Manage supply requests and deliveries between hubs and stores | See user accounts or revenue |
| repair_staff | Assigned stores | Update machine status, see the maintenance schedule | See revenue or user data |
| admin | One store | Update, remove, or unlock user accounts for their store, create manager accounts, appeal to a super_admin | See other stores, change the store list or store and hub keys |
| super_admin | Whole country | Everything above, plus register stores and hubs and revoke store and hub keys | n/a |

  * Each role is a Django group, and the store or region is checked on every request. The app and the server talk through token authentication, and password strength checks are added on top of that. 

  * Stores share their data with each other, so every store already has a copy of each account, including the password hash. When an account_user opens the app at any store, that store checks the login on its own and does not need to contact any other store. This means that login still works when other stores are offline.
  
  * Without a central server, stores talk to each other directly (peer to peer), so each one has to decide whether a message really came from another store. Each node (every store and supply hub) has its own key pair. It signs every batch of changes and every login token it sends with its private key. The receiver checks the signature with the sender's public key. A super_admin adds a node's public key when the store or hub is registered, and the key is copied to every other node. If a node is lost or hacked, a super_admin revokes its key.
    * Each store keeps track of what has changed since its last sync and sends those changes to the other stores every so often. If two stores changed the same thing, the newer change wins.

* **Data Encryption**: Explanation of how data will be encrypted (at rest and in transit).  
  * All traffic uses HTTPS, both between the app and a store and between one store and another.

  * Passwords are hashed with Django's default PBKDF2. A hash can't be turned back into a password. Email and other fields are all 
  encrypted, which means that the app can read them back when it needs to.

  * Stripe handles our card payment data. We store only Stripe's payment reference and payment status.

  * Stores only share what other stores needs to serve the user (the account, preferences, points), payment information and location are never copied.
  
* **Compliance**: Relevant data protection laws.  
  * Using Stripe keeps card numbers off our servers, which helps reduce what we are responsible for.
   
* **Sensitive data**  
  * User data: payment information (Stripe), email, location, password hash
  * Store data: revenue reports, inventory and supply levels
  * Machine maintenance logs, messages between stores, and store signing keys. The signing keys are the most important because anyone holding one can pretend to be that store.
 
* **Privacy**  
  * Users opt in to every feature that uses personal data: location, drink preferences and email.
  * Because stores copy accounts to each other, a user's data lives in many different places. We limit this by only sharing the fields other stores need, and never payment or location data.
  * Deleting an account is a change like any other. It reaches every store the next time they sync, and each store removes the account's personal data from its copy. The account itself is kept without any personal data, so the user's past orders and payments at other stores stay valid.

  
## **10\. Testing Strategy**

* **Unit Testing**:  
  * Automated unit tests will be developed alongside core modules to validate functionality prior to code merges.  
  * **P2P Network & Synchronization**: Validate direct store-to-store P2P state synchronization within regional clusters and offline local transaction caching during network outages.  
  * **CSV Ingestion Modules**: Test validation logic for repair\_staff maintenance logs (verifying fields: store address, machine type code, operational date, status date, and machine status codes: normal, repair-start, repair-end, warning, error, out-of-order, schedule-service) and logistics\_manager supply records.  
  * **Safety Constraints & Route Optimization**: Verify that automated machine shutdown routines trigger immediately when a warning status operational timer expires, that `error` and `schedule-service` statuses set one-week and one-month service deadlines, and that every machine is flagged before it exceeds the maximum service interval. Test the route optimization algorithm to ensure travel time minimization for scheduled repair stops.  
  * **Supply Forecasting**: Verify that the seasonal forecasting model produces a daily forecast for each store and supply item for the upcoming month from an imported supply usage CSV, and that it captures seasonal patterns in test data.
  * **Refunds**: Verify that canceling an order before its drinks are made refunds it immediately, and that orders whose drinks have been made cannot be canceled or refunded.
  * **Distance & Geographic Validation**: Test supply hub delivery constraints to enforce the 1,000-mile max delivery limit from supply hubs.  
  * **Role-Based Access Control (RBAC)**: Validate strict store-level boundaries ensuring admin and manager roles cannot query data outside their assigned store, while super\_admin retains nationwide access.  
* **Manual & Integration Testing**:  
  * **Test Data**: All testing uses the seeded dataset defined in the Test Data section of the Requirements Document:
    * 7 supply hubs (Regions A–G), each with a recorded location, a logistics_manager account, and a starting stock of supplies
    * 20 stores in Region C, and at least 5 stores within 200 miles in each region neighboring Region C, each with a recorded location, a manager account, and starting inventory
    * A repair_staff account assigned to Region C's stores, with machines covering all seven machine statuses
    * At least one account_user and one general_user
  * **Regional Cluster Deployment**: Test multi-store network behavior using the 20-store test cluster in Region C (Logan, UT) and the neighboring regional store clusters (minimum 5 stores per neighboring region within 200 miles of Region C).  
  * **CSV Edge-Case & Error Reporting**: Manually verify line-by-line error reporting for malformed CSV uploads (e.g., invalid machine status codes or improper date formats) without database state corruption.  
  * **Supply Hub Failover**: Simulate supply requests across the 7 regional hubs (Chicago, New Jersey, Logan, Dallas, Atlanta, Phoenix, Boise) to confirm cross-region delivery within 1,000 miles.


## **11\. Risks and Mitigations**

* **Identified Risks**: List of known risks (e.g., technology choice, dependencies).  
* **Mitigation Plans**: Strategies for addressing these risks.  
    
* **User Geolocation**  
  * Risk: Geolocation shows how close a user is to the store. If it leaks, someone else could track the user.
  * Mitigation: Location is sent over HTTPS, it's only used to work out distance, and not stored after. Users can turn it off and pick a pickup time instead

* **User Input (AI)**  
  * Risk: Bad input could make the AI reveal information it should not have.
  * Mitigation: Users do not type directly into the recommendation AI. Where they do type (preferences, complaints), the input is checked and cleaned before it reaches the model.

* **Payment Information**  
  * Risk: Handling payments means a breach could cause financial harm.
  * Mitigation: Stripe handles all our card details, so our server never stores them.

* **Allergies**  
  * Risk: A customer with an allergy could get sick or be seriously harmed by one of our drinks.
  * Mitigation: Every drink lists its allergens clearly before the user buys it.
 
* **User Information**  
  * Risk: An account could be taken over and used to buy drinks or read personal data.
  * Mitigation: Passwords are hashed, sensitive fields are encrypted, and a user can contact an admin to freeze an account or reset a password.
     
* **Store Revenue Information**  
  * Risk: A manager account could be hacked and revenue data could be stolen.
  * Mitigation: Managers and admins must use longer passwords, with special characters. Managers only see their own store's data.

* **Legal Issues**  
  * Risk: A customer could try to hold the company responsible, for example, if an AI made a drink that has something they are allergic to.
  * Mitigation: Guests see a warning when they order an AI made drink. Account users agree to terms when they sign up.

* **Hacked Store**
  * Risk: Someone takes over one store's machine or steals its signing key. Because every store holds a copy of every account, they would also get every user's email and password hash.
  * Mitigation: Hashes are salted and slow to guess, so a stolen hash is hard to use. A stolen key only lets the attacker act as that one store, and a super_admin can revoke it. Every request between stores is logged.
  * Tradeoff: We copy accounts to every store so that any store can log a user in without asking another. That makes one hacked store cost more. We accept this because keeping each account at one store locks users out when that store is down.

* **Fake Timestamps**
  * Risk: The newest change wins, so someone with a stolen store key could mark a change with a future time and it would beat real data.
  * Mitigation: Every change is signed. A store ignores changes with a time too far ahead of its own clock, and ignores anything signed by a revoked key.

* **Conflicting Data**
  * Risk: Two stores can change the same thing before they sync, and one change gets lost. Points are the worst case, because a user could spend the same points at two stores.
  * Mitigation: Points are saved as a list of earn and spend entries instead of one number. Stores only add entries, and the lists are combined when they sync, so nothing gets overwritten.

* **Slow Updates**
  * Risk: A change only reaches other stores at the next sync. If an admin freezes a hacked account, other stores keep accepting it until then.
  * Mitigation: Freezing an account and revoking a store key are sent right away instead of waiting for the next sync.

* **Role or Scope Bypass**
  * Risk: A manager sees another store's revenue, or a repair worker sees user data.
  * Mitigation: The server checks the role and the scope on every request using the user's token, not anything the app sends. We test every role against what they should be able to do.

* **Fake Supply Requests or Machine Records**
  * Risk: Someone creates a fake supply request, or changes a machine's status to hide an overdue repair. An error must be fixed within a week and schedule service within a month, so a changed status can hide a missed deadline
  * Mitigation: Only logistics_manager and manager can make supply requests, and only for their own scope. Only repair_staff and the machine can change a machine's status. Every change is logged with who made it and when.    

**Interactions Diagram**

Below is a breakdown of interactions in the CodePop app. 
```mermaid
 graph LR 
  %% System Actors & Clients
  subgraph Actors["System Actors & Clients"]
    App["CodePop Mobile/Web App (Customer)"]
    LogisticsMgr["Logistics Manager Dashboard"]
    RepairStaff["Repair Staff Dashboard"]
  end

  %% Protocols & AI Engines
  subgraph Protocols["Communication Protocols & Engines"]
    HTTP["HTTP Request / REST APIs"]
    ORM["Django's ORM (Local Store DB)"]
    P2P["Peer-to-Peer (P2P) Protocol"]
    LogisticsAI["CSV Ingestion & Seasonal Forecasting Model"]
    RouteAI["CSV Ingestion & Route Optimizer AI"]
  end
  
  %% External APIs
  subgraph External["External Cloud Services & APIs"]
    FCM["Firebase Cloud Messaging (Push Notifications)"]
    Stripe["Stripe API (Payments & Refunds)"]
    DialoGPT["DialoGPT / HuggingFace (AI Complaint Bot)"]
    MapBox["MapBox SDK (Geolocation & Store Suggestions)"]
  end
  
  %% Local Store DB
  subgraph LocalDB["Local Store Database (PostgreSQL)"]
    DB_Cooler["Cooler Storage & Order Codes"]
    DB_Orders["Orders & Drink Customizations"]
    DB_Inventory["Store Inventory & Syrup Levels"]
    DB_Accounts["Login & Accounts (Store RBAC)"]
    DB_Maintenance["Machine Status & Fail-Safe State"]
    DB_Analytics["Store Revenue & Analytics"]
  end
  
  %% Decentralized Network
  subgraph Decentralized["Nationwide Decentralized Network & Logistics"]
    Hubs["7 Regional Supply Hubs (Regions A-G)"]
    Stores["Regional Store Nodes (Region C: 20 stores)"]
    Machines["Automated Machine Kiosks (Auto Safety Shutdown)"]
  end
  
  %% Connections
  App -->|HTTPS / REST| HTTP
  App -->|Local Node Operations| ORM
  
  HTTP -->|Handled by SDK| FCM
  HTTP -->|Payment Auth| Stripe
  HTTP -->|Complaints Prompt| DialoGPT
  HTTP -->|Handled by SDK| MapBox
  
  ORM --> DB_Cooler
  ORM --> DB_Orders
  ORM --> DB_Inventory
  ORM --> DB_Accounts
  ORM --> DB_Maintenance
  ORM --> DB_Analytics

  ORM <-->|Direct Regional Sync| P2P
  P2P <-->|Inter-Store Network| Stores
  
  LogisticsMgr -->|Upload Supply CSV| LogisticsAI
  LogisticsAI -->|Supply Usage Forecast| Hubs
  Hubs -->|Hub Delivery < 1000 mi| Stores
  
  RepairStaff -->|Upload Maintenance CSV| RouteAI
  RouteAI -->|Optimized Travel Itinerary| Machines
  Machines <-->|Status Sync & Safety Shutdown| DB_Maintenance

  ```
