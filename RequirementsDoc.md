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

- Almost everything about the way the business is run, at least from the perspective of the user (particularly the stores and app) should be machine run.
- Each manager must be able to effectively run their own store.
- Most store locations will not have a human worker, but rather just the soda-making robots.
- When picking up their drink, the customer must not be required to interact with another human. The sole requirement for a customer to pick up their drink must be to input an order code given to them at checkout into the pickup cooler.

**Payment System:** *(M)*

- The app must have a method of processing payments whenever an order is placed, and ensuring that each payment has been properly received by the system *before* the drink begins being made at a store.
- If the customer cancels their order *before* the order is fulfilled, a refund must be processed and sent to the customer.
- A system must be implemented to track revenue and spending for each location.

**Flavor Syrup Tracking System:** *(M)*

- There must be a system that allows authorized users (super admins, admins, managers, and staff) to remotely check levels of each syrup and add-in at their respective locations.
- Warnings to order new inventory must be sent to the manager whenever a syrup or add-in gets low.
- The app must have an analytics feature that can learn how much a syrup or add-in is used at each location in order to give the authorized user an estimation of how much of that syrup or add-in should be ordered for the upcoming month.

**Order pickup tracking system:** *(S)*

- Each store should have a system that keeps track of the amount of time that each drink that has already been made has been sitting in a pickup cooler to prevent coolers from getting full.
  - The system should be able to analyze the volume of orders received at each store location over time to determine how many pickup coolers a particular location should have.
  - On the customer side, if the number of available pickup coolers gets low, the system should send a notification to the user's instance of the app to remind them to pick up their order.
  - On the store side, if pickup coolers are filling up, order fulfillment should be slowed or halted until other customers pickup existing orders.
    - After a certain amount of time (perhaps an hour), older orders should be thrown out to make room for new orders. The app should warn customers that if they do not pick up their order in a timely manner, the drink may be thrown out and no refund will be granted.

**Manager Dashboard:** *(M)*

- The app and web app must both feature dashboards for the store managers to access. The dashboards will contain relevant and up-to-date information on the status of the store. Admin and super admin accounts should also be able to access the same information on these dashboards. Note that mentions of "managers" in the points below also refer to admins and super admins.
- Managers must be able to view syrup levels at their store.
- Managers must be able to view machine status from within the dashboard to verify that everything is functioning properly.
- The dashboard must show a grid of all available sodas, syrups, and add-ins at a store and their respective levels. Managers must be able to sort this grid by how much of each remains (by percentage).
- The dashboard must display a grid with each cooler alongside their full or empty status. If a cooler is full (in-use), the grid must display the amount of time the drink has been sitting in the cooler.
- The dashboard must display a list of the orders that have been processed at the store. Orders that are "in-progress" or being fulfilled at a later time must be displayed at the top of the list. Managers must also be able to view past orders, including whether or not they were canceled, picked up, or thrown out.
- The manager must be able to view current revenue information for their store within the dashboard.
- The dashboard must display the average time between a drink being made and picked up by the customer as well as the stats of how long people are waiting to receive their order (i.e., how long it takes a drink to be made).

**Logistics Manager Dashboard:** *(M)*

- The app and web app must feature a dashboard for logistics managers to be able to view the same information that managers can manage, but logistics managers must be able to access this information for local stores in their region.
- Logistics managers must be able to manage the routing of supplies used by stores they manage using the dashboard.
- The dashboard must display an option to analyze patterns of supply usage from a CSV file using an AI.
- The logistics manager dashboard must be able to update or create supply schedules based on supply usage patters for the locations they manage using the dashboard.

**Repair Staff Dashboard:** *(M)*

- The app and web app must feature a dashboard for repair staff to be able to view the status of machines as well as machine repair/maintenance schedules for these machines they are in charge or at store locations they manage.
- The dashboard must allow repair staff to import repair schedules from a CSV file, which should include store location, machine type, the date the machine began being operational, machine status, and the date that status was recorded.
- The dashboard should keep track of the maximum time a machine with a warning can remain operational before shutting down without being serviced.

**AI Help Bot:** *(C)*

- The app could have an AI chatbot that helps customers with issues that they may be having with the app.
- The help bot should be able to resolve most customer service needs.
- The help bot built into the app should also be able to design a drink for the customer.
- The help bot should have thorough knowledge of how the app works and what features it does and does not have.
- The help bot could be able to view certain information about the user's account, particularly favorite drinks and order history. However, the help bot should *never* be able to view the user's personal information, including contact and payment information.
- The help bot must not be able to manage payments or issue refunds.

**Member Loyalty Program:** *(C)*

- The app could have a program that allows an authenticated (logged-in) user to earn points every time they purchase drinks.
- Users can use their points to order free drinks.
- As users earn points, they could "level-up" to incentivize saving their points.
- Larger drinks or drinks with more add-ins will cost more points than smaller sizes or drinks with few or no add-ins.
- The number of points users earn will be equivalent to 10% of the money spent on a drink. For example, if a user spends $5.00 on a drink, they should get back 50 points. Purchasing the same drink with points would then cost 500 points. This could be considered the same as having a 10-drink punch card, assuming each drink the user buys costs the same amount.
- As with the payment system, the system must ensure that the proper number of points have been deducted from the customer's account before a drink order begins fulfillment at the store. If the user cancels their order before the drink is made, points will be refunded to their account.

**Social Media:** *(C)*

- Whenever a user favorites or orders a drink, there could be a link to post the drink configuration on social media (i.e. X, Instagram, Facebook). The post will also include a link to download the CodePop app. This will generate free marketing for the service.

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
