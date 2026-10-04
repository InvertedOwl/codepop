# **Code Pop High-Level Design Document**

**Introduction**

* Purpose  
* Scope  
* Audience  
  **System Overview**  
* Problem Statement  
* Proposed Solution  
* Hardware Platform  
  * Mobile  
  * Laptop and Desktop

  **Architecture Design**

* Architecture Overview: Explanation of the overall architecture (monolithic, microservices, etc.)  
* Component Diagram: Diagram showing major system components and their relationships  
* Technology Stack: Technologies and frameworks used (e.g., languages, databases, servers)  
  * React Native  
  * Django  
  * PostgreSQL  
  * AI

  **Modules and Components (Internal Interfaces)**

* Module Overview: Description of key modules or components, their responsibilities, and interactions  
* Data Flow Diagram (DFD): Illustration of how data moves between components  
* Component Interaction: Details on how system components will communicate (e.g., APIs, web services)  
  **Data Design**  
* Data Model: High-level structure of data, including key entities and relationships  
* Database Design: Type of database used (relational, NoSQL, etc.), major tables, and relationships  
* Data Access Layer: Overview of how data is accessed, stored, and retrieved (e.g., ORM, SQL)  
  **Integration Points (External Interfaces)**  
* External Systems: Description of external systems or services the app will integrate with  
* APIs: List of public/external APIs, endpoints, methods, and data contracts  
  * Payment System: Stripe  
  * Geolocator: MapBox  
  * AI Chatbot: DialoGPT  
  * Notifications: Firebase Cloud Messaging (FCM)

  **User Interface (UI) Design Overview**

* UI/UX Principles: High-level UI/UX principles (e.g., responsiveness, accessibility)  
* Mockups: High-level mockups or wireframes of key screens  
* Navigation Flow: Overview of how users will navigate the app  
  **Input and Output (I/O)**  
* Input  
* Output  
  **Security and Privacy**  
* Authentication and Authorization: Description of user roles and permission management  
* Data Encryption: Explanation of how data will be encrypted (at rest and in transit)  
* Compliance: Relevant data protection laws (GDPR, HIPAA)  
* Privacy  
  **Testing Strategy**  
* Unit Testing  
* Manual Testing  
  **Risks and Mitigations**  
* Identified Risks: List of known risks (e.g., technology choice, dependencies)  
* Mitigation Plans: Strategies for addressing these risks  
  * User Geolocation  
  * User Input (AI)  
  * Payment Information  
  * Allergies  
  * User (Account) Information  
  * Location Revenue Information  
  * Legal Issues

---

## **1\. Introduction**

**Purpose**: 

**Scope**: 

**Audience**: 

## **2\. System Overview**

**Problem Statement**: 

**Proposed Solution**: 

**Hardware Platform**:  


* **Mobile**:  
  * **App**:  
    
  * **Website**:  
    
  * **Touchscreen**:  
   
  * **Gestures**:  
    
  * **Portrait vs. Landscape**:  
    
* **Laptop/Desktop**:  
  * **Website**:  
    
  * **Touchscreen Laptops**:  
   

## **3\. Architecture Design**

* **Architecture Overview**:   
  
* **Component Diagram**: Diagram showing major system components and their relationships.  
* **Technology Stack**:  
  Technologies and frameworks used (e.g., languages, databases, servers).  
  * **React Native (Frontend):**   
    
  * **Django(Backend):**  
    
  * **PostgreSQL(Database):**  
  
  * **Artificial Intelligence (AI)**:  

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
      * Uses Stripe to manage and verify payments
    * Order completion scheduling
      * Handles scheduling of orders at times in the future while the store is open should the user prefer to pick up the drink at a much later time than when the drink is ordered, even if nearby
      * If the user grants location permissions, this module will use geolocation to determine when to start making the soda (generally if the user is within 500 yards of the store at the scheduled time)
      * If the user does not grant location permissions, they may press a button that allows them to start the order immediately.
        * Also provides a list of CodePop stores in order of location (or, if the user does not grant location permissions, provides a list of all stores), along with pickup time, and handles sending each order to the selected store
  * Components
    * Order service: Manages order placement and status tracking
    * Payment service: handles payment transactions, including refunds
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
      * Asks the user if they want a refund or a drink remade if the user's message includes the word "refund" or "return"
      * Walks user through what is required for a refund to be issued
      * Does not process refunds itself, as this must be approved by a human
    * Initiates remake of a drink
    * Respond to the user's inquiries
      * Responds in under two seconds
  * Components:
    * Chatbot Service: Uses a local language model to respond to the user's prompts in a conversational manner
    * Refund Service: Notifies a human in customer service that a user has requested a refund and waits for them to approve it
* **Machine Maintenance Module:**
  * Responsibilities
    * Repair schedules
      * Handles the storage and retrieval of established machine repair schedules
      * Allows repair schedules to be imported from CSV files
    * Machine status
      * Handles the storage and retrieval of current machine statuses and the last repair/service date
    * Scheduled repairs/service notifications
      * Notifies the repair staff on the repair staff dashboard of upcoming and overdue scheduled repairs/service
  * Components
    * Schedule Service: Handles repair schedules
    * Status Service: Handles machine statuses
    * Notification service: Handles alerts and notifications on the repair staff dashboard


## **5\. Data Design**

### **Data Model:**

* **Key Entities**  
 
* **Relationships**  
 

### **Database Design:**

* **Relational Database (PostgreSQL):**
* **Major Tables in PostgreSQL** (Mapped from Django Models):  
   
* **Relationships in PostgreSQL:**  
  
* **Indexes**  

### **Data Access Layer:**


* **Data Access Patterns:**   
  
* **Migration Management:**  
  
* **Data Encryption:**  
  
* **Access Control:**  
  
* **Backup and Recovery:**  
  
## **6\. Integration Points (External Interfaces)**

* **External Systems and APIs:**  
  * **Payment System:** Stripe  
    
  * **Geolocation:** Mapbox  
    
  * **AI Chatbot:** DialoGPT from huggingface.co  
      
  * **Notifications**  
    * **Push:** 
      
    * **Email:** Django  
      

## **7\. User Interface (UI) Design Overview**

* **UI/UX Principles**: High-level UI/UX principles (e.g., responsiveness, accessibility).  
 
    
* **Mockups**: High-level mockups or wireframes of key screens.  
  * Color way  
    
  * Style Guide  
    

* **Navigation Flow**: Overview of how users will navigate the app.   
  * Pages:  
    

## **8\. Input and Output (I/O)**

* Input  
 

* Output  
 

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
| admin | Whole country | Manage user accounts, create manager accounts | Change the store list or store keys |
| super_admin | Whole country | Everything above, plus register stores and hubs and revoke store keys | n/a |

  * Each role is a Django group, and the store or region is checked on every request. The app and the server talk through token authentication, and password strength checks are added on top of that. 

  * Stores share their data with each other, so every store already has a copy of each account, including the password hash. When an account_user opens the app at any store, that store checks the login on its own and does not need to contact any other store. This means that login still works when other stores are offline.
  
  * Without a central server, stores talk to each other directly (peer to peer), so each one has to decide whether a message really came from another store. Each store has its own key pair. It signs every batch of changes it sends with its private key. The receiver checks the signature with the senders public key. A super_admin adds a store's public key when the store is registered, and the key is copied to the other stores. If a store is lost or hacked, a super_admin revokes its key.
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
  * Because stores copy accounts to eaach other, a user's data lives in many different places. We limit this by only sharing the fields other stores need, and never payment or location data.
  * Deleting an account is a change like any other. It reaches every store the next time they sync, and each store removes its copy.

  
## **10\. Testing Strategy**

* **Unit Testing**

* **Manual Testing**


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

## 