import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CheckRun,
  ModuleDescriptor,
  NotificationChannel,
  NotifierDescriptor,
  Watcher,
  WatcherPayload,
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = '/api';

  getModules(): Observable<ModuleDescriptor[]> {
    return this.http.get<ModuleDescriptor[]>(`${this.baseUrl}/modules`);
  }

  getNotifiers(): Observable<NotifierDescriptor[]> {
    return this.http.get<NotifierDescriptor[]>(`${this.baseUrl}/notifiers`);
  }

  getWatchers(): Observable<Watcher[]> {
    return this.http.get<Watcher[]>(`${this.baseUrl}/watchers`);
  }

  getWatcher(id: number): Observable<Watcher> {
    return this.http.get<Watcher>(`${this.baseUrl}/watchers/${id}`);
  }

  createWatcher(payload: WatcherPayload): Observable<Watcher> {
    return this.http.post<Watcher>(`${this.baseUrl}/watchers`, payload);
  }

  updateWatcher(id: number, payload: WatcherPayload): Observable<Watcher> {
    return this.http.put<Watcher>(`${this.baseUrl}/watchers/${id}`, payload);
  }

  deleteWatcher(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/watchers/${id}`);
  }

  toggleWatcher(id: number): Observable<Watcher> {
    return this.http.post<Watcher>(`${this.baseUrl}/watchers/${id}/toggle`, {});
  }

  runWatcherNow(id: number): Observable<CheckRun> {
    return this.http.post<CheckRun>(`${this.baseUrl}/watchers/${id}/run`, {});
  }

  updateWatcherSession(id: number, sessionData: Record<string, unknown>): Observable<Watcher> {
    return this.http.put<Watcher>(`${this.baseUrl}/watchers/${id}/session`, {
      session_data: sessionData,
    });
  }

  getChannels(): Observable<NotificationChannel[]> {
    return this.http.get<NotificationChannel[]>(`${this.baseUrl}/channels`);
  }

  createChannel(payload: {
    name: string;
    channel_type: string;
    config: Record<string, unknown>;
    is_active: boolean;
  }): Observable<NotificationChannel> {
    return this.http.post<NotificationChannel>(`${this.baseUrl}/channels`, payload);
  }

  updateChannel(
    id: number,
    payload: {
      name: string;
      config: Record<string, unknown>;
      is_active: boolean;
    }
  ): Observable<NotificationChannel> {
    return this.http.put<NotificationChannel>(`${this.baseUrl}/channels/${id}`, payload);
  }

  deleteChannel(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/channels/${id}`);
  }

  testChannel(id: number): Observable<{ status: string }> {
    return this.http.post<{ status: string }>(`${this.baseUrl}/channels/${id}/test`, {});
  }

  getRuns(watcherId?: number, limit = 50): Observable<CheckRun[]> {
    let params = new HttpParams().set('limit', limit);
    if (watcherId !== undefined) {
      params = params.set('watcher_id', watcherId);
    }
    return this.http.get<CheckRun[]>(`${this.baseUrl}/runs`, { params });
  }
}
