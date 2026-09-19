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
- One account must work at every CodePop location in the country. Someone who made an account in Utah must be recognized at a store in a different state without making multiple accounts.
- Because accounts hold payment information, payment history, and location history, access to an account must be protected against unauthorized use.

**Profile management:** *(M)*
- A change made from one location must also need to be applied everywhere the user orders, not just at the store they were at when they made it.
- User must be able to set or change their preferred location, which can be the new default store for their orders.
- User must be able to change their password if they end up forgetting it. 

**Favorite drinks:** *(M)* 
- Users must be able to save drinks they want to order again and reorder them with a tap of a button, without having to rebuild the customization.
- Users saved drinks belong to their own account rather than to a store, so a favorite drink must be orderable at any location that has the specific ingredients for their order.
- If a specific location cannot make a saved drink, the user must be told before they pay.

**Edit preferences:** *(S)* 
- Users should be able to record which sodas, syrups, and add-ins they like and dislike, so that the AI stops generating drinks they will not order.
- Preferences should apply to the users account everywhere, not per store.

**First-time user tutorial:** *(S)* 
- New users should be walked through ordering and customization the first time they use the app.
- The tutorial should cover the parts that are different from a normal drink app, especially the AI drink generation and the timing of when a drink starts being made.

**Choose time for drink to be ready:** *(S)* 
- Users should be able to put down a time on when they want their drink ready instead of having the app work it out as soon as they get it from their location.
- This covers users who will not share their location and users ordering ahead for a set time, so they could skip the wait and get their order as soon as they come in.
- The time should also be used when deciding which store can realistically fill the order.

**Rate drinks:** *(S)* 
- Users should be able to rate drinks they have ordered.
- Ratings should improve future recommendations for that user and help other customers judge which drinks are worth trying.
- If users does give a low rating support should try and reach out to them or reply to their reviews about any concerns or problems they had either with the app or the drink.

**Chat functionality with AI support staff:** *(C)* 
- Users should be able to get help without a person being there.
- Most locations have no staff, so a customer with a failed order or a broken machine has nobody to ask and needs another way to resolve it.
- Users should have an option to talk to real customer support through a phone call if they are frustrated with the AI.

**Loyalty program:** *(C)* 
- Regular customers should earn something back for ordering often.
- They should be able to gain points, and those points should be redeemable at any location, since a customer's relationship is with CodePop and not with one store.
- These points cannot be used at any other store other than CodePop.

**Social media functionality:** *(C)* 
- Users should be able to share their drinks they have created.
- Sharing brings in new customers at no cost.
- Non-users could click on the share link, and they should be taken to CodePop with a prompt to create an account. Once an account is created, and have followed the tutorial, they should be able to load the shared link from the user she got the link from automatically.

**Store selection:** *(M)*
- The app must suggest which store a user should order from based on their current location, so they do not have to work out which locations are nearby or which one can have their drink ready in time.
- The suggestion must be based on either the users current location together with their pickup time, or their preferred location.
- Users must be able to override the suggestion and pick a different store location.

### User requirements
**Manager:**
- Runs one store and can access that store's information only.
- Needs to see inventory, complaints, revenue, machine status, and order flow for their store.
- Needs the system to notify them when something needs attention rather than having to go check for it.
- Can issue refunds when needed.

**Account User:**
- A customer with an account can access their own information from any store location.
- Preferences, favorites, and order history are saved and follow them to any store.
- Gets drink suggestions based on their own preferences and past orders.
- Has the full set of ordering, customization, and payment features.

**General User:**
- A customer using CodePop without an account.
- Can order drinks on a one time without an account, their order history, and drink preferences are not saved.
- Gets randomized drinks based on popular flavors rather than personal preferences.

**Admin:**
- Manages user account data.
- Can remove or unlock user accounts.
- Can add manager accounts and grant permissions

**Super Admin:**
- Can access everything an admin can access, but for any store in any region.
- Manages accounts and permissions across the whole system.

**Logistics Manager:**
- Handles supply for a region and can access the store data, including current stock for all the stores in that region.
- Also has access to data from the supply hub or hubs they manage.
- Keeps stores stocked using local store supplies, local suppliers, and at least one of the seven supply hubs.
- Needs to know how supplies are being used rather than guessing, and to set supply schedules that match real usage.

**Repair Staff:**
- Handles machine upkeep at the store locations they manage.
- Needs to know the current condition of every machine they are responsible for.
- Needs repair schedules that reduce travel between all locations.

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
