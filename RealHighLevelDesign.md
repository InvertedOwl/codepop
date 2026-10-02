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
- Each page shall have an equal style and design language to improve readability
- The intention is to have the new pages be highly resposive
- For the redesign, the goal is to not devaite too far from the original design because of consideration of user frustration.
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
      - Repair Schedule button (Only repair staff) -> Repair scheudle page
      - Supply staff button (Only supply staff) -> Supply page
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
        - Choose favorites for drinks and ingedients
      - Settings (geolocation/push notifications/etc)
    - Cart Page:
      - List of current drinks
        - Shows all ingedients 
        - Shows cost
        - Shows picture
      - Sub total text
      - Checkout button -> Checkout page
    - Checkout page
      - Sub total
      - Tax
      - Payment button (Pay google, type in credit card)
      - Choose location (with or without geo location)
    - Confirmation page
      - Thanks for purchasing!
      - Estimated pick up time
      - Location
      - Close button
    - Drink design page
      - Mostly unchanged other than styling
      - addins, searchibg, removing
      - Add to card button -> cart page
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
  

* **Mockups**: Wireframes of each page (some are full mockups) **Any gray boxes mean its not styled yet**
- Navigation ![nav bar](misc/image.png)
- Home Page ![alt text](misc/image-1.png)
- Login Page ![alt text](misc/image-2.png)
- Signup Page ![alt text](misc/image-3.png)
- Account Page ![alt text](misc/image-4.png)
- Cart page ![alt text](misc/image-5.png)
- Checkout page ![alt text](misc/image-6.png)
- Confirmation page ![alt text](misc/image-7.png)
- Drink Design Page (Same as before but with new styling)
- Admin Dashboard (Same as before but with new styling)
- Super admin dashboard ![alt text](misc/image-8.png)
- Repair Schedule Dashboard ![alt text](misc/image-9.png)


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