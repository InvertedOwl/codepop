// Machines, Refunds & Remakes (Dev E).
// Screens in this module. RootNavigator registers every entry, so add new screens here, not there.
// Each entry: { name (the route name used by navigate), component, title (the header) }.
// managerPanels: this module's panels on the manager dashboard, in display order ({ key, title, component }).
// TODO(Sprint 3): add the Refund requests panel here.
import MachinesPanel from './panels/MachinesPanel';
import RepairDashboardScreen from './RepairDashboardScreen';

export const screens = [{ name: 'RepairDashboard', component: RepairDashboardScreen, title: 'Repair schedule' }];

export const managerPanels = [{ key: 'machines', title: 'Machines', component: MachinesPanel }];
