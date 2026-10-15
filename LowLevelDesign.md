# CodePop Low Level Design Document

## Introduction

<!-- TODO: Purpose of this document, what it covers, and who it is for. -->

## Backlog development plan

### Sprint breakdown

<!-- TODO: List each sprint with its priority (M/S/C), length, and goals. -->

* Sprint 1 **(M)**:
* Sprint 2 **(S)**:
* Sprint 3 **(C)**:

### Sprint Tasks Outline

#### Sprint 1

##### Front-End Team

* TODO

##### Middle-End Team

* TODO

##### Back-End Team

* TODO

#### Sprint 2

##### Front-End Team

* TODO

##### Middle-End Team

* TODO

##### Back-End Team

* TODO

#### Sprint 3

##### Front-End Team

* TODO

##### Middle-End Team

* TODO

##### Back-End Team

* TODO

### All Tasks Outline

<!-- TODO: Full task list grouped by feature, each tagged with its priority (M/S/C). -->

#### Redirects

* TODO

#### Home

* TODO

#### Sign Up / Create Account

* TODO

#### Sign In

* TODO

#### Complaints

* TODO

#### Saved Drinks / Favorites

* TODO

#### Preferences

* TODO

#### Pre-set Menu

* TODO

#### Drink Creation

* TODO

#### Randomly Generated Drinks

* TODO

#### Cart

* TODO

#### Purchase / Checkout

* TODO

#### Geolocation / Start Order Creation

* TODO

#### Confirmation

* TODO

#### Ratings

* TODO

#### Admin Dashboard

* TODO

#### Manager Dashboard

* TODO

## System architecture

<!-- TODO: Describe the overall architecture and how the front-end, middle-end, back-end, and external services interact. -->

## Subsystems and UML class diagrams

<!-- TODO: Add or update diagrams and describe each subsystem. -->

### App objects

<!-- TODO: diagram -->

### Main user flow

<!-- TODO: diagram -->

## User interfaces

### Accessibility

<!-- TODO: How the UI meets WCAG (color palette, screen readers, keyboard navigation, etc.). -->

### Flow and design for page layout

<!-- TODO: For each page, list its key elements, the functions it calls, and where it navigates. -->

#### Home Page

* TODO

#### Sign-In Page

* TODO

#### Sign-Up Page

* TODO

#### Account User Home Page

* TODO

#### Complaints Page

* TODO

#### Drink Design Page

* TODO

#### Cart Page

* TODO

#### Payment Page

* TODO

#### Confirmation Page

* TODO

#### Manager Dashboard

* TODO

#### Admin Dashboard

* TODO

## Database tables

<!-- TODO: Fill in fields, data types, and constraints for each table. -->

### User Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Preference Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Order Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Drink Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Inventory Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Payment Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Notification Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Code Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Revenue Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Inventory (items that must be in the database)

| Sodas | Syrups | Add-ins |
| :---- | :---- | :---- |
| | | |

### Backend UML

<!-- TODO: diagram -->

### Module functions

<!-- TODO: Diagram or list of functions for each module. -->

#### Manager Dashboard Module

* TODO: List functions

#### User Management Module

The User Management Module is split into the three services described in the High-Level Design: the User service, the Authentication service, and the Recommendation service. Every function checks the role of the user calling it as well as the store scope they have access to via their login token rather than values the app sends to prevent manipulation of these values or malicious injection. "Admin for the user's store" means the target user's `homeStoreId` is one of the admin's StaffAssignment stores.

##### User service

###### RequestUserInfo

```js
RequestUserInfo(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`: the id of the user to look up |
| **Permissions** | The user themselves; an admin for the user's store; a super_admin |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Searches for the user's preferences in the Preference table |
| **Returns** | The User (id, username, decrypted email, role, homeStoreId, preferredStoreId, isFrozen, dateJoined, lastLogin) and a list of their Preferences (ingredientId, preferenceType). Never returns `password` or `emailHash`. |
| **Errors** | User not found; caller not permitted |

###### CreateUserAccount

```js
CreateUserAccount(Username : string, Password : string, Email : string, Role : string = "account_user", Preferences : Preference[])
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `Username`, `Password`, `Email`; `Role` (defaults to `account_user`); `Preferences`: a list of (ingredientId, preferenceType) pairs |
| **Permissions** | Anyone can create an `account_user`. An admin can create a `manager` for their own store. Only a super_admin can create other staff roles (logistics_manager, repair_staff, admin, super_admin). |
| **Behavior** | 1. Checks the password strength and that the username and `emailHash` are unique <br> 2. Hashes the password (PBKDF2/Argon2), encrypts the email, and stores the email's `emailHash` <br> 3. Creates the User row with `homeStoreId` and `dateJoined` set <br> 4. Adds a Preference row for each preference <br> 5. For staff roles, adds the StaffAssignment row and writes an AuditLog entry <br> 6. Calls `SendConfirmationEmail()` |
| **Returns** | The new User, or an error |
| **Errors** | Username or email already in use; weak password; invalid role; caller not permitted |

###### EditUser

```js
EditUser(UserID : int, Username? : string, Password? : string, Email? : string, Role? : string, Preferences? : Preference[])
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`; every other parameter is optional, and only the fields that are given are changed |
| **Permissions** | The user themselves (all fields except `Role`); an admin for the user's store; a super_admin. An admin who needs a change outside their authority (e.g., on a logistics_manager account) submits an Appeal instead. |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Updates each field that was given. A new password is re-hashed. A new email is re-encrypted, its `emailHash` is recomputed, and it must be confirmed again. <br> 3. If `Preferences` is given, replaces the user's Preference rows with the new list <br> 4. Writes an AuditLog entry with the before and after values for role changes and changes made by an admin |
| **Returns** | The updated User, or an error |
| **Errors** | User not found; username or email already in use; invalid role; caller not permitted |

###### DeleteUser

```js
DeleteUser(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`: the id of the user to delete |
| **Permissions** | The user themselves; an admin for the user's store; a super_admin |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Deletes the user's Preference, FavoriteDrink, Rating, and StaffAssignment rows <br> 3. Sets `userId` to null on the user's Orders so store revenue history is kept <br> 4. Deletes the User row <br> 5. Writes an AuditLog entry |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User not found; caller not permitted |

##### Authentication service

###### AuthenticateUser

```js
AuthenticateUser(UsernameOrEmail : string, Password : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UsernameOrEmail`: the username or the email address; `Password` |
| **Permissions** | Anyone |
| **Behavior** | 1. Looks up the user by username, or by `emailHash` if an email was given <br> 2. Verifies the password against the stored hash <br> 3. Rejects frozen accounts and accounts whose email is not confirmed <br> 4. Updates `lastLogin` <br> 5. Issues a signed login token (JWT) that every store node accepts, so the user stays signed in when they reopen the app |
| **Returns** | The login token, the user's id, and their role |
| **Errors** | Invalid username/email or password (one message for both); account frozen; email not confirmed |

###### SendConfirmationEmail

```js
SendConfirmationEmail(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the user who needs to confirm their email |
| **Permissions** | Called by `CreateUserAccount()` and `EditUser()`; the user themselves can ask for it to be sent again |
| **Behavior** | 1. Creates a single-use confirmation token that expires <br> 2. Emails the user a link containing the token |
| **Returns** | True if the email was sent, or an error |
| **Errors** | User not found; email already confirmed; email could not be sent |

###### ConfirmEmail

```js
ConfirmEmail(Token : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `Token`: the token from the confirmation link |
| **Permissions** | Anyone holding a valid token |
| **Behavior** | 1. Checks that the token is valid, unused, and not expired <br> 2. Marks the user's email as confirmed and marks the token as used |
| **Returns** | True if the email was confirmed, or an error |
| **Errors** | Token invalid, used, or expired |

###### EndSession

```js
EndSession(Token : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `Token`: the caller's login token |
| **Permissions** | The token's owner |
| **Behavior** | 1. Revokes the login token so it can no longer be used <br> 2. The app deletes its stored copy of the token |
| **Returns** | True if the user was signed out |
| **Errors** | Token invalid |

###### GetAccessibleInterfaces

```js
GetAccessibleInterfaces(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the signed-in user |
| **Permissions** | The user themselves |
| **Behavior** | 1. Reads the user's role <br> 2. Maps the role to the interfaces it may open (e.g., manager → manager dashboard; admin → admin dashboard for their store; super_admin → super admin dashboard) <br> 3. Adds the stores or region the dashboards are limited to, from StaffAssignment or `regionId` |
| **Returns** | A list of interfaces and the stores or region each one covers |
| **Errors** | User not found |

###### SetUserFrozen

```js
SetUserFrozen(UserID : int, Frozen : bool)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the account to freeze or unfreeze; `Frozen`: true to freeze, false to unfreeze |
| **Permissions** | An admin for the user's store; a super_admin. Any other admin request goes through an Appeal. |
| **Behavior** | 1. Sets `isFrozen` on the user <br> 2. When freezing, revokes the user's login tokens so they are signed out <br> 3. Writes an AuditLog entry |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User not found; caller not permitted |

##### Recommendation service

###### GetOrderHistory

```js
GetOrderHistory(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`: the user whose orders are returned |
| **Permissions** | The user themselves; an admin for the user's store; a super_admin |
| **Behavior** | 1. Searches the Order table for orders with this `userId`, newest first, including their drinks |
| **Returns** | A list of Orders, or an error |
| **Errors** | User not found; caller not permitted |

###### AddFavoriteDrink / RemoveFavoriteDrink

```js
AddFavoriteDrink(UserID : int, DrinkID : int)
RemoveFavoriteDrink(UserID : int, DrinkID : int)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`; `DrinkID`: the drink to favorite or unfavorite |
| **Permissions** | The user themselves |
| **Behavior** | Add: creates a FavoriteDrink row. Adding a favorite that already exists does nothing. <br> Remove: deletes the FavoriteDrink row if it exists. |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User or drink not found; caller not permitted |

###### GetFavoriteDrinks

```js
GetFavoriteDrinks(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`: the user whose favorites are returned |
| **Permissions** | The user themselves |
| **Behavior** | Searches the FavoriteDrink table for this user and loads each drink |
| **Returns** | A list of Drinks |
| **Errors** | User not found; caller not permitted |

###### RateDrink

```js
RateDrink(UserID : int, DrinkID : int, OrderID : int, Rating : int, Comment? : string)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`; `DrinkID`; `OrderID`: the order the drink came from; `Rating`: 0 to 5 stars; `Comment`: an optional review |
| **Permissions** | The user themselves |
| **Behavior** | 1. Checks that the order belongs to the user and contains the drink <br> 2. Creates a Rating row, or updates the user's existing rating for this drink, since a user can rate each drink at most once |
| **Returns** | The saved Rating, or an error |
| **Errors** | Order does not belong to the user or does not contain the drink; rating out of range |

#### Order Management Module

The Order Management Module is split into the three services described in the High-Level Design: the Order service, the Payment service, and the Order completion service. As in the User Management Module, the caller's identity, role, and store scope come from their login token, not from values the app sends. Orders are store-local data. Each order is written only by the store node that owns it, and every write also adds a SyncOutbox row in the same transaction. Staff can only see orders for the stores in their scope (`Order.objects.for_user()`).

An order moves through the following statuses. No other transitions are allowed.

| From | To | Triggered by |
| :---- | :---- | :---- |
| (new) | `scheduled` | `CreateOrder()` with `StartMethod = scheduled_time` |
| (new) | `waiting_to_start` | `CreateOrder()` with `StartMethod = start_button` or `geolocation` |
| `scheduled` | `waiting_to_start` | Order completion service, when the scheduled time is close |
| `waiting_to_start` | `in_progress` | The user presses start, the user comes within 500 yards of the store (geolocation), or the scheduled time arrives. Only allowed once a payment for the order has succeeded. |
| `in_progress` | `ready` | The store system, after the order is placed in a pickup cooler |
| `ready` | `picked_up` | The store system, when the pickup code is entered at the cooler |
| `ready` | `thrown_out` | The store system, when the order has waited in the cooler too long |
| `scheduled`, `waiting_to_start` | `canceled` | The user or store staff. Not allowed once `startedAt` is set. |

##### Order service

###### CreateOrder

```js
CreateOrder(UserID? : int, StoreID : int, Items : OrderItem[], StartMethod : string, ScheduledReadyTime? : datetime, StripeID? : string, OriginalOrderID? : int)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `UserID`: the user placing the order; left out for general users ordering without an account <br> `StoreID`: the store that will make the order <br> `Items`: a list of (drinkId, quantity) pairs; must contain at least one item <br> `StartMethod`: `start_button`, `scheduled_time`, or `geolocation` <br> `ScheduledReadyTime`: when the user wants the order ready; required when `StartMethod` is `scheduled_time` <br> `StripeID`: the Stripe PaymentIntent id from checkout, if the order has been paid for <br> `OriginalOrderID`: the order being remade, for free remakes only |
| **Permissions** | Anyone can create an order for themselves. If `UserID` is given, it must match the caller's login token. Only the AI Chatbot Module's Remake service and staff for the original order's store can set `OriginalOrderID`. |
| **Behavior** | 1. Checks that the store exists, is active, and (for `start_button`) is open now. A `ScheduledReadyTime` must be in the future and within the store's `openingHours`. <br> 2. Checks that every drink exists, is active, and that the store has stock of each drink's ingredients. Stock is not reduced yet; it is reduced when the order moves to `in_progress`. <br> 3. Inside `transaction.atomic()`, creates the Order row with `storeId`, `userId`, `startMethod`, `scheduledReadyTime`, and `createdAt`. The status is `scheduled` for `scheduled_time` and `waiting_to_start` otherwise. <br> 4. Creates an OrderItem row for each item, copying the drink's current `basePrice` into `unitPrice` <br> 5. Calculates `totalPrice` from the OrderItems on the server. Prices sent by the app are ignored. A remake order has a `totalPrice` of 0. <br> 6. Generates a unique `pickupCode` and the order's QRCode row <br> 7. Adds a SyncOutbox row for the Order and its OrderItems <br> 8. If `StripeID` is given, passes it to the Payment service, which verifies the PaymentIntent with Stripe and creates the Payment row <br> 9. Sends the user an order update Notification |
| **Returns** | The new Order (see `GetOrderInfo()`), or an error |
| **Errors** | No items given; drink not found or inactive; ingredient out of stock; store not found, inactive, or closed; scheduled time invalid; payment could not be verified; caller not permitted |

###### GetOrderInfo

```js
GetOrderInfo(OrderID : int, PickupCode? : string)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `OrderID`: the order to look up <br> `PickupCode`: required for general users, who have no login token to prove the order is theirs |
| **Permissions** | The user who placed the order; a general user who gives the order's `PickupCode`; a manager or admin for the order's store; a super_admin |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table. If the order belongs to another store, the request is sent to that store's node, or to a peer holding its backup copy if that node is offline. <br> 2. Loads the order's OrderItems and each item's Drink with its DrinkIngredients <br> 3. Loads the order's Payments and any Refunds |
| **Returns** | The Order (id, userId, storeId, status, startMethod, scheduledReadyTime, totalPrice, originalOrderId, createdAt, startedAt, readyAt, pickedUpAt), its items (drink details, quantity, unitPrice), and a payment summary (amount, paymentMethod, paymentStatus, refunded amount). `pickupCode`, the QR code, and `coolerId` are only returned to the user who placed the order and to staff for the order's store. Card details are never returned. |
| **Errors** | Order not found; pickup code incorrect; caller not permitted. An order outside the caller's scope returns "not found" so callers cannot tell which order IDs exist. |

###### UpdateOrder

```js
UpdateOrder(OrderID : int, Status? : string, AddItems? : OrderItem[], RemoveItems? : int[], StartMethod? : string, ScheduledReadyTime? : datetime, CoolerID? : int)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `OrderID`; every other parameter is optional, and only the fields that are given are changed <br> `Status`: the new status (see the status table above) <br> `AddItems`: a list of (drinkId, quantity) pairs to add <br> `RemoveItems`: a list of drink ids to remove <br> `StartMethod`, `ScheduledReadyTime`: change how or when the order starts <br> `CoolerID`: the pickup cooler the order was placed in; required when `Status` is `ready` |
| **Permissions** | The user who placed the order may change items, `StartMethod`, and `ScheduledReadyTime`, start the order (`in_progress` with `start_button`), and cancel it. The store system and staff for the order's store may make any allowed status change and set `CoolerID`. A super_admin may cancel any order. |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table <br> 2. Rejects changes to items, `StartMethod`, and `ScheduledReadyTime` once `startedAt` is set. Items also cannot change once a payment has succeeded; the user cancels and orders again instead. <br> 3. Adds or removes OrderItem rows and recalculates `totalPrice`. The order must still have at least one item afterward. <br> 4. If `Status` is given, checks that the change is allowed by the status table, then: <br> &nbsp;&nbsp;• `in_progress`: checks for a successful payment, sets `startedAt`, and adds InventoryUsage rows (reason `order`) for each ingredient used <br> &nbsp;&nbsp;• `ready`: sets `readyAt` and `coolerId`, marks the PickupCooler as in use, and sends the user a pickup Notification with the QR code <br> &nbsp;&nbsp;• `picked_up` / `thrown_out`: sets `pickedUpAt` (for `picked_up`) and frees the PickupCooler <br> &nbsp;&nbsp;• `canceled`: asks the Payment service to refund every successful payment automatically. Inventory is not touched because the drinks were never made. <br> 5. Adds a SyncOutbox row for the change, inside the same transaction as steps 3 and 4 <br> 6. Sends the user an order update Notification for any status change, and writes an AuditLog entry when staff cancel an order |
| **Returns** | The updated Order (see `GetOrderInfo()`), or an error |
| **Errors** | Order not found; status change not allowed; order already started; order already paid (for item changes); no successful payment (for `in_progress`); order would have no items; drink not found or inactive; cooler not found or in use; caller not permitted |

#### Soda Catalog Module

The Soda Catalog Module is split into the three services described in the High-Level Design: the Product service, the Customization service, and the Inventory service. As in the other modules, the caller's identity, role, and store scope come from their login token, not from values the app sends. Drinks and Ingredients are shared by all stores. Inventory is store-local data: each store's Inventory rows are written only by that store's node, and every write also adds a SyncOutbox row in the same transaction. An Inventory row's `quantity` is never set directly; it is the sum of its InventoryUsage rows, so changes from different nodes merge correctly.

An ingredient is **in stock** at a store when the store's Inventory row for it has a `quantity` greater than 0. A drink can be made at a store when, for every DrinkIngredient in the drink, the store's `quantity` of that ingredient is at least the DrinkIngredient's `amount`.

##### Product service

###### GetMenu

```js
GetMenu(StoreID? : int, DrinkIDs? : int[])
```

| | |
| :---- | :---- |
| **Service** | Product service |
| **Parameters** | `StoreID`: the store the user is ordering from; when left out, availability is not checked <br> `DrinkIDs`: limits the result to these drinks; when left out, the whole menu is returned |
| **Permissions** | Anyone, including general users without an account |
| **Behavior** | 1. Searches the Drink table for drinks with `source = menu` and `isActive = true`. Seasonal drinks are only included when today is between `availableFrom` and `availableUntil`. If `DrinkIDs` is given, only those drinks are searched, and they may also be custom drinks. <br> 2. Loads each drink's DrinkIngredients and their Ingredients <br> 3. If `StoreID` is given, calls `CheckInventory()` for the store and marks each drink that cannot be made as unavailable. Unavailable drinks are still returned so the app can show them greyed out. <br> 4. Loads each drink's average rating and number of ratings from the Rating table |
| **Returns** | A list of Drinks (id, name, size, iceLevel, basePrice, isSeasonal, availableUntil, average rating, number of ratings, `isAvailable`) and, for each drink, its ingredients (ingredientId, name, category, amount, unit). `isAvailable` is only present when `StoreID` is given. |
| **Errors** | Store not found or inactive. Drink IDs that are not found or are inactive are left out of the result rather than causing an error. |

###### GetIngredients

```js
GetIngredients(StoreID? : int, Category? : string)
```

| | |
| :---- | :---- |
| **Service** | Product service |
| **Parameters** | `StoreID`: the store the user is ordering from; when left out, availability is not checked <br> `Category`: `soda`, `syrup`, `cream`, or `add-in`; when left out, every category is returned |
| **Permissions** | Anyone, including general users without an account |
| **Behavior** | 1. Searches the Ingredient table for ingredients with `isActive = true`, filtered by `Category` if given <br> 2. If `StoreID` is given, calls `CheckInventory()` for the store and marks each ingredient that is out of stock as unavailable |
| **Returns** | A list of Ingredients (id, name, category, unit, and `isAvailable` when `StoreID` is given), grouped by category. Used to build the drink creation screen and the preferences screen. |
| **Errors** | Store not found or inactive; invalid category |

##### Customization service

###### CreateCustomDrink

```js
CreateCustomDrink(Name? : string, Size : string, IceLevel : string, Ingredients : DrinkIngredient[], Source : string = "manual")
```

| | |
| :---- | :---- |
| **Service** | Customization service |
| **Parameters** | `Name`: an optional name for the drink; defaults to a name built from its soda and first syrup (e.g., "Coke + Vanilla") <br> `Size`: `small`, `medium`, or `large` <br> `IceLevel`: `none`, `light`, `medium`, or `heavy` <br> `Ingredients`: a list of (ingredientId, amount) pairs; must contain at least one soda <br> `Source`: `manual` (defaults) or `ai_generated` |
| **Permissions** | Anyone can create a `manual` drink. Only the AI Recommendation Module can create an `ai_generated` drink. |
| **Behavior** | 1. Checks that `Size` and `IceLevel` are valid, that every ingredient exists and is active, that each `amount` is greater than 0, that no ingredient is listed twice, and that at least one ingredient is a soda <br> 2. Inside `transaction.atomic()`, creates the Drink row with `source`, `size`, `iceLevel`, `isActive = true`, and `createdAt`. `createdByUserId` is set from the caller's login token, or null for general users. <br> 3. Calculates `basePrice` on the server from the drink's size and ingredients. Prices sent by the app are ignored. <br> 4. Creates a DrinkIngredient row for each ingredient <br> Stock is not checked here, since the drink may be ordered later or at another store. `CreateOrder()` checks stock when the drink is ordered. Drinks are never edited after they are created; to change a drink, the app creates a new one so past orders keep their original recipe. |
| **Returns** | The new Drink with its ingredients (same format as one entry of `GetMenu()`), or an error |
| **Errors** | Invalid size or ice level; ingredient not found or inactive; amount invalid; duplicate ingredient; no soda given; caller not permitted |

##### Inventory service

###### CheckInventory

```js
CheckInventory(StoreID : int, IngredientIDs? : int[], DrinkIDs? : int[])
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`: the store whose stock is checked <br> `IngredientIDs`: limits the result to these ingredients; when left out, every ingredient the store stocks is checked <br> `DrinkIDs`: the drinks to check; when left out, every active menu drink is checked |
| **Permissions** | Anyone can see whether ingredients are in stock and whether drinks can be made. Quantities, threshold levels, and forecasts are only returned to a manager or admin for the store, a logistics_manager for the store's region, and a super_admin. |
| **Behavior** | 1. Searches the store's Inventory table for the requested ingredients. If the store belongs to another node, the request is sent to that store's node, or to a peer holding its backup copy if that node is offline. An ingredient with no Inventory row for the store counts as out of stock. <br> 2. Marks each ingredient as in stock or out of stock, and as low when `quantity` is at or below `thresholdLevel` <br> 3. Loads each requested drink's DrinkIngredients and marks each drink as able or unable to be made. A drink that cannot be made lists the ingredients it is missing. <br> 4. For staff callers, loads the store's SupplyForecast rows for the next 30 days and estimates the date each ingredient will run out by subtracting the predicted daily usage from the current `quantity` |
| **Returns** | For every caller: a list of ingredients (ingredientId, name, `inStock`) and a list of drinks (drinkId, `canBeMade`, missing ingredientIds). Drinks that cannot be made should be taken off the menu for this store. <br> For staff: each ingredient also includes `quantity`, `thresholdLevel`, `isLow`, `lastUpdated`, and `predictedRunOutDate` (null if no forecast exists or the ingredient is not expected to run out in the next 30 days). |
| **Errors** | Store not found or inactive; store node and its backups unreachable |

###### UpdateInventory

```js
UpdateInventory(StoreID : int, IngredientID : int, ChangeAmount : float, Reason : string, OrderID? : int)
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`; `IngredientID`: the ingredient whose stock changed <br> `ChangeAmount`: the change in the ingredient's unit; negative for usage and waste, positive for restocks <br> `Reason`: `order`, `restock`, `waste`, or `correction` <br> `OrderID`: the order that used the stock; required when `Reason` is `order` |
| **Permissions** | `order`: only the Order service, when an order moves to `in_progress` (see `UpdateOrder()`). `restock`, `waste`, and `correction`: a manager or admin for the store, or a super_admin. A delivered Shipment also calls this with `restock` for each ShipmentItem. |
| **Behavior** | 1. Searches for the store's Inventory row for the ingredient. A `restock` for an ingredient the store does not stock yet creates the row with the ingredient's default `thresholdLevel`. <br> 2. Checks that `ChangeAmount` has the right sign for `Reason` (negative for `order` and `waste`, positive for `restock`) <br> 3. Inside `transaction.atomic()`, adds an InventoryUsage row, recalculates `quantity` from the InventoryUsage rows, and sets `lastUpdated`. A `quantity` below 0 is stored as is (the store used more than was recorded) and is flagged for correction rather than rejected, so an order that is already being made is never stopped. <br> 4. Adds a SyncOutbox row for the Inventory and InventoryUsage changes in the same transaction <br> 5. If `quantity` dropped from above `thresholdLevel` to at or below it, sends a low stock Notification (with `inventoryId`) to the store's managers and admins. If it dropped to 0 or below, the Notification says the ingredient is out of stock and that drinks using it are off the menu. <br> 6. Writes an AuditLog entry for `correction` and `waste` changes |
| **Returns** | The updated Inventory row (ingredientId, quantity, thresholdLevel, isLow, lastUpdated), or an error |
| **Errors** | Store or ingredient not found; invalid reason; change amount has the wrong sign or is 0; `OrderID` missing for `order`; inventory row not found (for anything other than `restock`); caller not permitted |

###### CheckForecastedShortages

```js
CheckForecastedShortages(StoreID : int, DaysAhead : int = 7)
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`; `DaysAhead`: how far ahead to warn about shortages (defaults to 7 days) |
| **Permissions** | Run once a day by the store node for each of its stores. A manager or admin for the store, or a super_admin, can also run it from the manager dashboard. |
| **Behavior** | 1. Calls `CheckInventory()` for the store to get each ingredient's `quantity` and `predictedRunOutDate` <br> 2. Selects the ingredients whose `predictedRunOutDate` is within `DaysAhead` days and that have no Shipment for the store that is `planned` or `in transit` and arrives before that date <br> 3. Sends one low stock Notification to the store's managers and admins listing those ingredients and their predicted run-out dates. An ingredient that was already reported in the last 24 hours is not reported again. |
| **Returns** | The list of ingredients expected to run low (ingredientId, name, quantity, predictedRunOutDate) |
| **Errors** | Store not found; no forecast exists for the store (the Notification says forecasts are missing instead); caller not permitted |

#### AI Recommendation Module

The AI Recommendation Module is split into the two components described in the High-Level Design: the Data Analysis service and the AI Model. As in the other modules, the caller's identity and role come from their login token, not from values the app sends. The module does not own the Ingredient, Drink, or Inventory tables. It reads them through the Soda Catalog Module (`GetIngredients()`, `CheckInventory()`), so the rules for what counts as "in stock" are defined in one place.

The AI Model chooses ingredients by flavor, using a **flavor profile** for each ingredient. A flavor profile is a set of tags that say what the ingredient tastes like (its `flavor` tags), and which syrup and soda flavors it goes well with (its `pairs_with_syrup` and `pairs_with_soda` tags). In the current codebase this data is kept in the `type` and `best-match-*` columns of `Sodas.csv`, `Syrups.csv`, and `AddIns.csv`. How flavor profiles are stored is left to the database design. This module only requires that it can look up an ingredient's flavor profile by `ingredientId` rather than by name, so that renaming an ingredient or adding one to the catalog cannot silently break the match. The module never writes flavor data while handling a request; all similarity calculations are done in memory, so two requests at the same time cannot interfere with each other.

Two terms are used throughout this module:

* **Similarity** between two sets of tags is the cosine similarity of their tag vectors (the same method `drinkAI.py` uses with `CountVectorizer`). The tag vectors are built once when the service starts and rebuilt whenever a flavor profile changes.
* **Counted orders** are orders that started being made (`startedAt` is set). Canceled orders are not counted, since their drinks were never made.

##### AI Model

###### GetAvailableOptions

```js
GetAvailableOptions(StoreID : int, UserID? : int, Categories? : string[])
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `StoreID`: the store the drink will be ordered from <br> `UserID`: the user the drink is being generated for; left out for general users <br> `Categories`: limits the result to these categories (`soda`, `syrup`, `cream`, `add-in`); when left out, every category is returned |
| **Permissions** | Called only by other AI Recommendation Module functions (e.g., `GenerateDrink()`); it is not exposed to the app. The app uses `GetIngredients()` to build its own screens. |
| **Behavior** | 1. Calls `GetIngredients(StoreID, Categories)` to get the active ingredients and whether each one is in stock at the store. Only drink ingredients are returned, so physical supplies such as cups, lids, and straws are never offered. <br> 2. Removes every ingredient that is out of stock. "Out of stock" uses the Soda Catalog Module's definition (`quantity` is 0 or less). Ingredients that are low but not out are kept. <br> 3. If `UserID` is given, loads the user's Preference rows. Ingredients the user dislikes are removed, since the AI must never suggest them. Ingredients the user likes are marked as liked. <br> 4. Loads the flavor profile for each remaining ingredient. An ingredient with no flavor profile is left out, since the AI cannot place it in a drink, and a warning is logged so the profile can be added. <br> 5. Checks that the result contains at least one soda and one syrup, since every generated drink needs both |
| **Returns** | The available ingredients grouped by category. Each one has ingredientId, name, unit, `isLiked` (only when `UserID` is given), and its flavor profile. Quantities and threshold levels are never returned, since this data is used to build drinks for customers. |
| **Errors** | Store not found or inactive; user not found; not enough ingredients in stock to build a drink (no soda or no syrup available) |

###### GetTasteProfile

```js
GetTasteProfile(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `UserID`: the user whose tastes are summarized |
| **Permissions** | Other AI Recommendation Module functions; the user themselves. Admins and managers cannot view it, since it is built from the user's personal history and is not needed to run a store. |
| **Behavior** | 1. Loads the user's Preference, FavoriteDrink, and Rating rows, and their counted orders from the last 180 days through `GetOrderHistory()` <br> 2. Gives each ingredient a score by adding up the following, using the ingredients of each drink involved: <br> &nbsp;&nbsp;• a `like` preference: +3 <br> &nbsp;&nbsp;• each favorite drink containing it: +3 <br> &nbsp;&nbsp;• each rated drink containing it: +2 for 5 stars, +1 for 4, 0 for 3, −1 for 2, −2 for 0 or 1 <br> &nbsp;&nbsp;• each counted order containing it: +1, halved for every 60 days since the order <br> These weights are starting values to be tuned once real data is available. <br> 3. Ingredients the user dislikes are not scored. They are put in a separate `excluded` list, so callers can never suggest them no matter how high their score would be. <br> 4. Turns ingredient scores into flavor scores by adding each ingredient's score to each of its `flavor` tags <br> 5. Counts the number of preferences, favorites, ratings, and orders used. If there are fewer than 3 in total, the profile is marked as a cold start so callers know to fall back on popular choices. <br> The profile is calculated each time it is requested and is not stored, so it is always current and deleting a user leaves no profile behind. |
| **Returns** | `ingredientScores` (ingredientId, score), sorted highest first; `flavorScores` (tag, score); `excluded` (ingredientIds the user dislikes); `triedIngredientIds` (ingredients in any of the user's counted orders); `isColdStart` |
| **Errors** | User not found; caller not permitted |

###### GenerateDrink

```js
GenerateDrink(StoreID : int, UserID? : int, Size : string = "medium", IceLevel : string = "medium")
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `StoreID`: the store the drink will be ordered from <br> `UserID`: the user the drink is for; left out for general users <br> `Size`: `small`, `medium` (default), or `large` <br> `IceLevel`: `none`, `light`, `medium` (default), or `heavy` |
| **Permissions** | Anyone, including general users. If `UserID` is given, it must match the caller's login token. Limited to 10 requests per minute for each user (or each IP address for general users), since each request creates a Drink row. |
| **Behavior** | 1. Calls `GetAvailableOptions(StoreID, UserID)` <br> 2. Chooses the **seed flavors** the drink is built around: <br> &nbsp;&nbsp;• account users: calls `GetTasteProfile(UserID)` and uses the user's top-scoring syrups and their `flavorScores` <br> &nbsp;&nbsp;• general users, or account users whose profile is a cold start: calls `GetPopularIngredients(StoreID)` for the last 30 days and uses the top syrups. This replaces the hardcoded list of flavors in `views.py`. <br> 3. **Syrups:** chooses 1 or 2 different syrups. The first is chosen at random from the seed syrups, weighted by score. The second is chosen at random from the 5 available syrups most similar to the first. For account users, there is a 1 in 3 chance that the second syrup is one they have never ordered (not in `triedIngredientIds`), so they can find new favorites. <br> 4. **Soda:** compares the combined `flavor` tags of the chosen syrups with each available soda's `pairs_with_syrup` tags. If the user likes any available sodas, the one that matches best is used. Otherwise, one of the 5 best-matching sodas is chosen at random. <br> 5. **Add-ins and creams:** chooses 0 to 2 different add-ins or creams whose `pairs_with_syrup` tags match the syrups and whose `pairs_with_soda` tags match the soda. Ingredients the user likes are chosen first. <br> 6. Sets each ingredient's amount from the standard serving amount for its category and the drink's `Size`, kept in the AI module's configuration <br> 7. Builds a name from the soda and syrups (e.g., "Dr. Pepper + Coconut + Vanilla") and calls `CreateCustomDrink(Name, Size, IceLevel, Ingredients, Source = "ai_generated")`. `CreateCustomDrink()` sets the price and `createdByUserId`. <br> If any step has nothing to choose from, the step is retried with the next-best seed syrup, up to 3 times. AI-generated drinks that are never ordered or favorited are deleted by a nightly cleanup job after 7 days, so pressing the button repeatedly does not fill the Drink table. |
| **Returns** | The new Drink with its ingredients (same format as `CreateCustomDrink()`), plus a short `reason` the app can show (e.g., "Built around Vanilla, which you like" or "Built around Mango, popular at this store this month") |
| **Errors** | Any error from `GetAvailableOptions()`; invalid size or ice level; no drink could be generated after 3 tries; too many requests; caller not permitted |

###### GetRecommendations

```js
GetRecommendations(UserID : int, StoreID : int, Limit : int = 5)
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `UserID`: the user to recommend drinks to <br> `StoreID`: the store the user is ordering from <br> `Limit`: the number of drinks to return (default 5, at most 20) |
| **Permissions** | The user themselves |
| **Behavior** | 1. Calls `GetTasteProfile(UserID)` <br> 2. Collects the candidate drinks: every available drink from `GetMenu(StoreID)`, the user's favorites from `GetFavoriteDrinks()`, and the drinks from the user's counted orders. Each drink appears once. <br> 3. Calls `CheckInventory(StoreID, DrinkIDs)` and removes drinks the store cannot make. Also removes inactive drinks, drinks containing an `excluded` ingredient, and drinks the user rated 2 stars or lower. <br> 4. Gives each remaining drink a score: the sum of its ingredients' scores, plus its tags' `flavorScores`, plus 1 point for each star of its average rating above 3. Drinks the user ordered in the last 3 days lose 3 points, so the list does not keep showing the same drink. <br> 5. If the profile is a cold start, the drinks are ranked by `GetDrinkTrends(StoreID)` for the last 30 days instead <br> 6. Returns the `Limit` highest-scoring drinks, with no more than half of them being drinks the user has ordered before |
| **Returns** | A list of Drinks (same format as `GetMenu()`), each with a `reason` (e.g., "Because you like Vanilla", "One of your favorites", "Popular at this store") |
| **Errors** | User not found; store not found or inactive; caller not permitted. Having no drinks to recommend is not an error; an empty list is returned. |

##### Data Analysis service

Both functions in this service report on counted orders. For a single store, the query runs on that store's node. For a region or the whole company, the query is sent to each relevant store node and the results are combined, as described under Cross-Store Reporting in the High-Level Design. Results for past days do not change, so they may be cached for one hour.

###### GetPopularIngredients

```js
GetPopularIngredients(StoreID? : int, StartDate : date, EndDate : date, Category? : string, Limit : int = 10)
```

| | |
| :---- | :---- |
| **Service** | Data Analysis service |
| **Parameters** | `StoreID`: the store to report on; when left out, every store the caller can see is included <br> `StartDate`, `EndDate`: the dates to report on, at most one year apart <br> `Category`: limits the result to one category (`soda`, `syrup`, `cream`, `add-in`) <br> `Limit`: the number of ingredients to return (default 10, at most 100) |
| **Permissions** | Other AI Recommendation Module functions, which only receive ingredientIds and ranks. A manager or admin for the store; a logistics_manager for the store's region; a super_admin. Leaving out `StoreID` covers the caller's stores, the caller's region (logistics_manager), or every store (super_admin). |
| **Behavior** | 1. Sums the InventoryUsage rows with reason `order` in the date range, for each ingredient. This is the amount actually used, including drinks that were later thrown out, which is what stock planning needs. <br> 2. Counts the counted orders in the date range that contain each ingredient, through OrderItem and DrinkIngredient. This shows how many customers chose it. <br> 3. Calculates each ingredient's share of all orders, and its change in order count compared with the same number of days just before `StartDate` <br> 4. Ranks the ingredients by order count, filtered by `Category` if given |
| **Returns** | A list of ingredients (ingredientId, name, category, rank, totalUsed with its unit, orderCount, share of orders, change from the previous period). Other AI functions receive only ingredientId and rank. |
| **Errors** | Store not found; invalid date range; invalid category; caller not permitted |

###### GetDrinkTrends

```js
GetDrinkTrends(StoreID? : int, StartDate : date, EndDate : date, SortBy : string = "orders", Limit : int = 10)
```

| | |
| :---- | :---- |
| **Service** | Data Analysis service |
| **Parameters** | `StoreID`: the store to report on; when left out, every store the caller can see is included <br> `StartDate`, `EndDate`: the dates to report on, at most one year apart <br> `SortBy`: `orders`, `rating`, or `revenue` <br> `Limit`: the number of drinks to return (default 10, at most 100) |
| **Permissions** | Other AI Recommendation Module functions; a manager or admin for the store; a logistics_manager for the store's region; a super_admin. Leaving out `StoreID` works as in `GetPopularIngredients()`. |
| **Behavior** | 1. Adds up the `quantity` and `quantity × unitPrice` of the OrderItems in the counted orders in the date range, for each drink. Free remake orders are left out, so a drink is not counted twice. <br> 2. Loads each drink's average rating and number of ratings from Rating rows created in the date range. When `SortBy` is `rating`, drinks with fewer than 5 ratings are left out, so one 5-star rating cannot top the list. <br> 3. Menu drinks are listed one by one. Custom drinks are usually ordered only once each, so they are combined into two summary rows, "Custom drinks" and "AI-generated drinks". These rows show how often customers build their own drinks instead of ordering from the menu. <br> 4. Ranks the drinks by `SortBy` |
| **Returns** | A list of drinks (drinkId, name, rank, quantity ordered, revenue, average rating, number of ratings) and the two summary rows for custom and AI-generated drinks |
| **Errors** | Store not found; invalid date range; invalid sort; caller not permitted |

## System performance

<!-- TODO: Expected bottlenecks and how the system will handle load (scaling, caching, indexing, etc.). -->

## Security risks

<!-- TODO: Overview of the security model. -->

### Authentication and authorization

* TODO

### Data encryption

* TODO

### Compliance

* TODO

### Sensitive data

* TODO

### Privacy

* TODO

## Programming languages, libraries, frameworks, and third-party systems

### Front-End

* Framework:
* Languages:

### Middle-End

* Framework:
* Languages:

### Back-End

* Framework:
* Database:
* Languages:

### APIs & External Services

<!-- TODO: For each service, what it is used for and the integration steps. -->

* Payment system:
* Geolocation:
* Random drink generation:
* Complaints chatbot:
* Loading screens:

## Deployment plan

### 1. Development Environment Setup

* TODO

### 2. Staging Environment

* TODO

### 3. User Acceptance Testing (UAT)

* TODO

### 4. Production Environment Setup

* TODO

### 5. Production Deployment

* TODO

### 6. Post-Deployment Monitoring & Maintenance

* TODO

### 7. Scaling & Future Enhancements

* TODO
