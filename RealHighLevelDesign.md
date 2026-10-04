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
    
  * Components  
   
* **Soda Catalog Module:** Manages the inventory of soda products and custom drink options.  
  * Responsibilities  

  * Components  

* **Order Management Module:** Handles the order lifecycle from creation to delivery.  
  * Responsibilities  

  * Components  

* **AI Recommendation Module:** Provides personalized and randomized soda recommendations using AI.  
  * Responsibilities  

  * Components  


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