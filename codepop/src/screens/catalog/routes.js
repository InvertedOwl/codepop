// Inventory, Supply & Forecasting (Dev D).
// Screens in this module. RootNavigator registers every entry, so add new screens here, not there.
// Each entry: { name (the route name used by navigate), component, title (the header) }.
// managerPanels: this module's panels on the manager dashboard, in display order ({ key, title, component }).
import DrinkDesignScreen from './DrinkDesignScreen';
import MenuScreen from './MenuScreen';
import InventoryPanel from './panels/InventoryPanel';
import SupplyDashboardScreen from './SupplyDashboardScreen';

export const screens = [
  { name: 'Menu', component: MenuScreen, title: 'Menu' },
  { name: 'DrinkDesign', component: DrinkDesignScreen, title: 'Build a drink' },
  { name: 'SupplyDashboard', component: SupplyDashboardScreen, title: 'Supply dashboard' },
];

export const managerPanels = [
  { key: 'inventory', title: 'Inventory, supply requests, shipments', component: InventoryPanel },
];
