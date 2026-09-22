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

### Non-functional Requirements

**Responsive:**
*(M)* 
**Error Messages:**
*(M)*
**Cross Browser Capability:**
*(S)* 
**Security:**
*(M)*
**Scalability:**
*(S)* 
**Availability:**
*(C)* 
**Maintainability:**
*(M)* 
**Accessible:**
*(S)* 
**Reporting:**
*(S)*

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
Use cases describe the interactions between CodePop users and the system that allow users to accomplish meaningful goals. The use cases identified for the existing CodePop application are primarily divided between customer interactions and administrative interactions. The current application supports customer account creation and authentication, drink creation and AI-assisted drink generation, shopping-cart management, ordering and payment, drink pickup, customer service, refunds and remakes, ratings, and drink preferences. The application also provides an administrative dashboard for managing user accounts.

The following use cases represent the primary interactions documented in
the existing CodePop application. They will serve as the basis for the
use case diagrams developed during the design phase.

CodePop
| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-01 | Create Customer Account | User | The user creates a CodePop account by providing the required account information. |
| UC-02 | Authenticate | User | The user logs into CodePop using their account credentials. |
| UC-03 | Manage Session | User | The user logs out of their CodePop account. |
| UC-04 | Create Custom Drink | User | The user creates a drink by selecting a size, ice preference, soda, and available ingredients. |
| UC-05 | Generate AI Drink | User | The user requests an AI-generated drink recommendation. |
| UC-06 | Modify Recommended Drink | User | The user modifies an AI-generated drink before adding it to an order. |
| UC-07 | Select Premade Drink | User | The user selects an available premade drink to add to an order. |
| UC-08 | Manage Cart | User | The user reviews, edits, or removes drinks from their cart. |
| UC-09 | Select Store | User | The user selects a preferred store or is provided with a suggested store based on their current location and preferred pickup time. |
| UC-10 | Place Order | User | The user completes checkout and submits payment for the drinks in their cart. |
| UC-11 | Coordinate Drink Pickup | User | The user provides or confirms the information needed to have an order prepared and retrieved. |
| UC-12 | Retrieve Drink | User | The user retrieves a completed drink from the designated pickup location. |
| UC-13 | Rate Drink | User | The user provides a rating for a purchased drink. |
| UC-14 | Save Drink Preference | User | The user saves a drink or drink characteristics as a preference for future use. |
| UC-15 | Request Refund | User | The user requests a refund for an order through the customer service system. |
| UC-16 | Request Drink Remake | User | The user requests that a drink from an existing order be remade. |
| UC-17 | Request Customer Assistance | User | The user communicates with the CodePop customer service system to ask questions or submit complaints. |

#### Store Administration and Operations Use Cases

Administrative Use Cases
| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-18 | View Store Information | Admin / Manager / Staff | An authorized store employee views information associated with their assigned store. |
| UC-19 | Manage Store Information | Admin / Manager | An authorized administrator or manager manages information for their assigned store. |
| UC-20 | View Store Orders | Admin / Manager / Staff | An authorized store employee views orders associated with their assigned store. |
| UC-21 | Manage Store Orders | Admin / Manager / Staff | An authorized store employee manages order information and processing for their assigned store. |
| UC-22 | View User Accounts | Admin / Super Admin | An authorized administrator views CodePop user accounts within their permitted scope. |
| UC-23 | Edit User Account | Admin / Super Admin | An authorized administrator modifies permitted information associated with a user account. |
| UC-24 | Delete User Account | Admin / Super Admin | An authorized administrator removes a user account within their permitted scope. |
| UC-25 | Access Cross-Store Information | Super Admin | A super administrator accesses information associated with any CodePop store location. |

#### Supply and Logistics Use Cases

| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-26 | View Supply Information | Logistics Manager | A logistics manager views supplies associated with stores and supply hubs within their management region. |
| UC-27 | Manage Store Supplies | Logistics Manager | A logistics manager manages supplies required by stores within their region. |
| UC-28 | Manage Supply Hub | Logistics Manager | A logistics manager manages a supply hub assigned to them. |
| UC-29 | Coordinate Supply Delivery | Logistics Manager | A logistics manager coordinates the routing and delivery of supplies to stores. |
| UC-30 | Coordinate Inter-Region Supply Delivery | Logistics Manager | A logistics manager coordinates supply deliveries between regions when the destination is within the permitted 1000-mile range. |
| UC-31 | Manage Local Supplier Supplies | Logistics Manager | A logistics manager coordinates supplies obtained from local suppliers for stores they manage. |
| UC-32 | Analyze Supply Usage | Logistics Manager | A logistics manager uses AI to identify patterns in supply usage from a CSV file. |
| UC-33 | Create Supply Schedule | Logistics Manager | A logistics manager creates a supply schedule based on supply usage information. |
| UC-34 | Update Supply Schedule | Logistics Manager | A logistics manager updates an existing supply schedule based on supply usage information. |
| UC-35 | Import Supply Usage Data | Logistics Manager | A logistics manager imports a CSV file containing supply usage data for analysis. |

### Machine Maintenance Use Cases

| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-36 | View Machine Status | Repair Staff | Repair staff view the status of machines at the store locations they manage. |
| UC-37 | Manage Repair Schedule | Repair Staff | Repair staff manage repair schedules for machines at the locations they are responsible for. |
| UC-38 | Import Repair Schedule | Repair Staff | Repair staff import repair and machine-status information from a CSV file. |
| UC-39 | Update Machine Status | Repair Staff | Repair staff update the recorded status of a machine. |
| UC-40 | Schedule Machine Maintenance | Repair Staff | Repair staff schedule maintenance for machines requiring service. |
| UC-41 | Optimize Repair Schedule | Repair Staff | Repair staff optimize machine repair schedules to minimize travel time while satisfying required service constraints. |
| UC-42 | Monitor Maintenance Requirements | Repair Staff | Repair staff identify machines requiring service based on machine status and maximum permitted service intervals. |

##### System and Infrastructure Use Cases

| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-43 | Communicate with Regional Stores | Store System | A store communicates directly with other stores in its region without relying on a centralized CodePop server. |
| UC-44 | Communicate with Supply Hubs | Store System / Supply Hub | Stores and supply hubs exchange information necessary to coordinate supply delivery. |
| UC-45 | Identify Available Store | CodePop System | The system identifies an appropriate store based on the user's current location and preferred pickup time or the user's preferred location. |

#### User Role Access Requirements

| Role | Scope of Access | Primary Responsibilities |
|---|---|---|
| `super_admin` | All store locations | Access data for any store location. |
| `admin` | Assigned store | Access information for their own store. |
| `manager` | Assigned store | Access information for their own store and manage store operations. |
| `staff` | Assigned store | Access information for their own store and perform permitted store operations. |
| `user` | Own information across stores | Place and manage customer orders and access their own information from any store. |
| `logistics_manager` | Assigned region and managed supply hub(s) | Manage supplies, supply routing, usage analysis, and supply schedules. |
| `repair_staff` | Assigned store locations | Manage machine repair and maintenance schedules for assigned locations. |


The use cases above represent user goals rather than individual interface
controls. For example, selecting "Add to Cart" is considered part of
managing a cart or placing an order rather than a separate top-level use
case.

Similarly, the individual steps involved in requesting a refund or drink
remake are considered part of the corresponding use case rather than
separate use cases.

The use case diagrams should identify the actors that initiate each use
case and the relationships between related use cases. Detailed technical
implementation, including user interface design, database operations,
API endpoints, and specific software components, is outside the scope of
the requirements model.

![Alt text](misc/useCaseDiagram_HighLevel_OverallSystem.png)
![Alt text](misc/useCaseDiagram_HighLevel_CustomerOrdering.png)
![Alt text](misc/useCaseDiagram_HighLevel_SupplyCoordination.png)
![Alt text](misc/useCaseDiagram_HighLevel_MachineMaintenance.png)
![Alt text](misc/useCaseDiagram_HighLevel_AdministrativeAccess.png)


#### Areas Requiring Additional Requirements Gathering

The current documentation establishes a User, manager, and Super role,
but does not provide sufficient information to define the manager's
interactions with the application. The documentation states "At least
one supply hub managed by a user with the logistics_manager role."
However, it's unclear whether one logistics manager manages exactly 
one hub, multiple hubs, multiple logistics managers can manage one 
hub, or each hub must have exacty one manager.

The project documentation also indicates that CodePop maintains inventory
information, but does not provide enough information to establish the
complete set of inventory management use cases.

These areas should be investigated during subsequent requirements
gathering before additional use cases are formally added to the project
scope.