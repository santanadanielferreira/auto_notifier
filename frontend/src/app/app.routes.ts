import { Routes } from '@angular/router';
import { ChannelsComponent } from './pages/channels/channels.component';
import { DashboardComponent } from './pages/dashboard/dashboard.component';
import { RunsComponent } from './pages/runs/runs.component';
import { WatcherFormComponent } from './pages/watcher-form/watcher-form.component';

export const routes: Routes = [
  { path: '', component: DashboardComponent },
  { path: 'watchers/new', component: WatcherFormComponent },
  { path: 'watchers/:id/edit', component: WatcherFormComponent },
  { path: 'channels', component: ChannelsComponent },
  { path: 'runs', component: RunsComponent },
  { path: '**', redirectTo: '' },
];
