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
- Multiple stores must be supported
- Stores must communicate with other stores
- Stores must communicate with supply locations
- The multi-store support must be decentralized
- Super admins can access any store
- Maintenence team access and keep track of the maintenence schedule
- Must support at least seven supply hubs
- Supply hubs must supply stores within their own region
- Supply hub regions must span within 1,000 miles.
- Supply hubs must be able to corridante supplies with 
- Logistics managers must be able to manage supply hubs
- Logisitics managers must be able to manage supply routing
- Logistics managers must be able to use AI to analyze supply usage
- Logistics managers must be able to create or update supply schedules
- Repair staff must be able to view every assigned location
- Repair staff must be able to import repair schedules from a CSV
- Machines must report it's status: normal, repair-start, repair-end, warning, error, out-of-order, and schedule-service.
- Repair staff must be able to track store addresses, statuses, type, dates, etc.
- Repair schedules must reduce travel times for repair staff
- Super admins must be able to access all information in any store
- Admins, managers, and staff must be only able to access their own store's info
- Users must be able to access their own information from any store
- Customers must be recommended a store from their current location
- Dashboards must be available to view roles: Logistics Manager, Repair staff
- Test data must include seven hubs, twenty stores in region c, five stores within 200 miles
- Individuals with new roles for each hub and region



**Should haves:**
- Stores respond quickly for super admins
- Visualizations should be supplied for supply routes
- Easy to use interface for logitstics managers to view supply usage patterns
- Easy to use interface for repair staff to use to see upcoming, overdue, warning, and critical repairs.
- CSV importing and exporting system for schedules and supplies
- Indicators for when supplies must come from another store, supplier or hub


**Could haves:**
- In depth visualation system for stores and hubs
- Notifications for repair stuff
- Supply charts and trends analysis
- Advanced filters
- Export reports
- Dashboard summaries


**Will not haves:**
- None "will not haves" as of yet

### Use case stories 
**Account user stories:**

**General user stories:**

**Admin User stories**

**Manager User stories**

**General system stories**


**Use Case Diagrams**
