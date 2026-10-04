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
 
* **Data Encryption**: Explanation of how data will be encrypted (at rest and in transit).  
  
* **Compliance**: Relevant data protection laws (GDPR, HIPAA).  
  
* **Sensitive data**  
 
* **Privacy**  
  
## **10\. Testing Strategy**

* **Unit Testing**

* **Manual Testing**


## **11\. Risks and Mitigations**

* **Identified Risks**: List of known risks (e.g., technology choice, dependencies).  
* **Mitigation Plans**: Strategies for addressing these risks.  
    
* **User Geolocation**  
  
* **User Input (AI)**  
  
* **Payment Information**  
  
* **Allergies**  
 
* **User Information**  
     
* **Location Revenue Information**  
 
* **Legal Issues**  
 

**Interactions Diagram**

## 