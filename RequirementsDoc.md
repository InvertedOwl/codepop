# CodePop Requirements Document

## Introduction

### Overview of CodePop

CodePop is an innovative beverage application that leverages advanced technology, including AI and automation, to redefine the customer experience in soda customization and ordering. Designed to function seamlessly across multiple platforms, including handheld devices and desktops, CodePop aims to provide users with a unique and efficient way to create, customize, and order their favorite drinks. The application is geared towards minimal human intervention, utilizing AI and automated systems to manage inventory, process orders, and provide customer support.

### Purpose of Requirements Document

The purpose of this requirements document is to provide a comprehensive outline for the functionality of the CodePop software. This document serves to keep developers and stakeholders on the same page in regards to basic requirements of CodePop going forward. 

### Introduction to MoSCoW Analysis

To effectively prioritize the requirements for this application, we will use MoSCoW analysis. This method categorizes requirements into four groups:

- **Must Have *(M)*:** Essential features needed for the application to function correctly.
- **Should Have *(S)*:** Important but not critical features that enhance user experience.
- **Could Have *(C)*S:** Desirable features that are not essential but could add value to the application.
- **Won’t Have *(W)*:** Features that are not relevant or feasible at this stage.

In this document, these categories will be indicated with the following abbreviations added to each requirement for clarity:
- **M** for Must Have
- **S** for Should Have
- **C** for Could Have
- **W** for Won’t Have

These abbreviations will facilitate a clear and efficient understanding of the priority and scope of each requirement.

## Requirements

### Functional Requirements

### Non-functional Requirements - This is my section!

### Non-functional Requirements

**Responsive:**
*(M)* Responsive: The application must be responsive, providing an optimal user experience across a variety of devices, including desktops, tablets, and mobile devices, with seamless adaptation to different screen sizes and orientations.

**Error Messages:**
*(M)* The application must provide clear, informative error messages for user interactions, invalid inputs, and system errors. Error messages should be concise, easy to understand, and where applicable, include suggestions for resolution.

**Cross Browser Capability:**
*(S)* The application must be compatible with the latest versions of major browsers, including Chrome, Firefox, Safari, and Edge, ensuring consistent functionality and user experience across all platforms.

**Security:**
*(M)* All sensitive data, including user credentials and payment information, and location data, must be encrypted using industry-standard encryption protocols, such as TLS (Transport Layer Security). Additionally, the application should adhere to best practices for secure coding and data handling to ensure the protection of all user information.

**Scalability:**
*(S)* The application must be designed to scale efficiently, handling an increasing number of user transactions and data volume without performance degradation, ensuring a consistent user experience.

**Availability:**
*(C)* Orders can only be placed when the store is open, but scheduled ordering is supported. The application must maintain an uptime of at least 99.9%, ensuring reliable access for users. While the store is closed, users can schedule orders to be processed once the store reopens.

**Maintainability:**
*(M)* The codebase must be modular, well-documented, and adhere to established coding standards to facilitate ease of maintenance, updates, and troubleshooting. This includes clear comments, structured code, and comprehensive documentation. Additionally, all dependencies, libraries, and frameworks used in the application should be kept up-to-date to ensure security, compatibility, and optimal performance.

**Accessible:**
*(S)* The application must comply with Web Content Accessibility Guidelines (WCAG) 2.1 to ensure that users with disabilities can navigate and use the application effectively. This includes avoiding problematic color combinations, such as red and green, and providing alternative text labels for color-based indicators.

**Reporting:**
*(S)* The system should include features for inventory management. It must automatically notify the manager when items are out of stock and generate detailed reports that can be sent to the developer for further analysis. Additionally, the system should provide the manager with financial reports, offering insights into revenue. This will ensure timely restocking, help in identifying inventory trends or potential issues, and provide a clear understanding of the store's financial performance

**Peer-to-Peer Synchronization Speed**
*(M)* Store locations must communicate directly with peer stores within their region to sync inventory and supply status without routing through a central server. Regional status updates must synchronize across local stores within 5 seconds under normal network conditions.

**Fault Tolerance &amp; Offline Autonomy**
*(M)* Each store location must maintain full ordering and operational capability during network outages. Upon network restoration, store nodes must automatically reconcile supply state and order history with neighboring store nodes and regional supply hubs.

**Automated Fail-Safe Enforcement**
*(M)* The system must automatically enforce machine safety constraints, immediately shutting down any automated drink machine operating under a `"warning"` status if the maximum permitted operational time threshold expires without completed service.

**Route Optimization Latency**
*(S)* The travel optimization module for `repair_staff` must calculate and render the most time-efficient routing schedule across assigned store locations within 3 seconds for up to 50 scheduled repair stops.

**CSV Import Ingestion &amp; Validation**
*(M)* Ingestion modules for `repair_staff` machine maintenance records and `logistics_manager` supply usage trends must parse, validate, and store CSV files containing up to 10,000 records within 2 seconds.

**CSV Error Reporting**
*(M)* Any invalid entry in uploaded CSV files (such as invalid machine status codes, incorrect address formats, or malformed dates) must be caught during parsing with precise line-by-line error messages without corrupting existing database state.

**Geographic Radius Calculation Accuracy**
*(S)* Supply hub logistics calculations must accurately verify and enforce the 1,000-mile max delivery distance constraint between supply hubs and stores across all 7 designated regions.

**Strict Role-Based Store Boundaries**
*(M)* System authorization must strictly enforce data isolation at the store level. Local `admin`, `manager`, and `staff` roles must be restricted to accessing data for their assigned store only. Nationwide visibility must be restricted to `super_admin` accounts.

**Multi-Store User Access Continuity**
*(M)* User account profiles and preferences must remain globally accessible across all store locations nationwide, allowing users to receive store suggestions based on current proximity or preferred pickup location.

**Nationwide Store Node Scalability**
*(S)* The decentralized system architecture must scale horizontally to support hundreds of active store locations across all 7 regions without experiencing performance degradation or requiring centralized database locks.


### Business Requirements

**As Little Human Input as Possible:**

**Payment System:** *(M)*

**Flavor Syrup Tracking System:** *(M)*

**Order pickup tracking system:** *(S)*

**Manager Dashboard:** *(M)*

**AI Help Bot:** *(C)*

**Member Loyalty Program:** *(C)*

**Social Media:** *(C)*

### User requirements
**Account creation:** *(M)* 

**Profile management:** *(M)* 

**Favorite drinks:** *(M)* 

**Edit preferences:** *(S)* 

**First-time user tutorial:** *(S)* 

**Choose time for drink to be ready:** *(S)* 

**Rate drinks:** *(S)* 

**Chat functionality with AI support staff:** *(C)* 

**Loyalty program:** *(C)* 

**Social media functionality:** *(C)* 

### User requirements
**Manager:**

**Account User:**

**General User:**

**Admin (us):**

### MosCow analysis
**Must haves:**

**Should haves:**

**Could haves:**

**Will not haves:**

### Use case stories 
**Account user stories:**

**General user stories:**

**Admin User stories**

**Manager User stories**

**General system stories**


**Use Case Diagrams**
