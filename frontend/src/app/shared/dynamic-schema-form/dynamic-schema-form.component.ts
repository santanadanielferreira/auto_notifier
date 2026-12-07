import { CommonModule } from '@angular/common';
import {
  Component,
  EventEmitter,
  Input,
  OnChanges,
  OnDestroy,
  Output,
  SimpleChanges,
  inject,
} from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Subscription } from 'rxjs';
import { JsonSchemaObject, JsonSchemaProperty } from '../../core/models';

export interface ParsedField {
  key: string;
  title: string;
  description: string;
  inputType: 'text' | 'password' | 'number' | 'date' | 'checkbox' | 'select';
  required: boolean;
  options: string[];
}

@Component({
  selector: 'app-dynamic-schema-form',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  template: `
    <form [formGroup]="form" class="schema-form">
      @for (field of fields; track field.key) {
        <div class="form-field">
          @if (field.inputType === 'checkbox') {
            <label class="checkbox-label">
              <input type="checkbox" [formControlName]="field.key" />
              <span>{{ field.title }}</span>
            </label>
          } @else {
            <label [for]="'fld-' + field.key">
              {{ field.title }}
              @if (field.required) {
                <span class="req">*</span>
              }
            </label>

            @if (field.inputType === 'select') {
              <select [id]="'fld-' + field.key" [formControlName]="field.key">
                @for (opt of field.options; track opt) {
                  <option [value]="opt">{{ opt }}</option>
                }
              </select>
            } @else {
              <input
                [id]="'fld-' + field.key"
                [type]="field.inputType"
                [formControlName]="field.key"
                [step]="field.inputType === 'number' ? 'any' : null"
              />
            }
          }

          @if (field.description) {
            <small>{{ field.description }}</small>
          }
        </div>
      }
    </form>
  `,
  styles: [
    `
      .checkbox-label {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        cursor: pointer;

        input[type='checkbox'] {
          width: auto;
        }
      }
      .req {
        color: var(--danger);
      }
    `,
  ],
})
export class DynamicSchemaFormComponent implements OnChanges, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private sub?: Subscription;

  @Input() schema: JsonSchemaObject | null = null;
  @Input() initialValue: Record<string, unknown> = {};
  @Output() valueChange = new EventEmitter<Record<string, unknown>>();
  @Output() validChange = new EventEmitter<boolean>();

  form: FormGroup = this.fb.group({});
  fields: ParsedField[] = [];

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['schema'] || changes['initialValue']) {
      this.buildForm();
    }
  }

  ngOnDestroy(): void {
    this.sub?.unsubscribe();
  }

  private buildForm(): void {
    this.sub?.unsubscribe();
    const schema = this.schema;
    if (!schema || !schema.properties) {
      this.fields = [];
      this.form = this.fb.group({});
      this.emitState();
      return;
    }

    const requiredSet = new Set(schema.required ?? []);
    const controls: Record<string, unknown> = {};
    const parsedFields: ParsedField[] = [];

    for (const [key, prop] of Object.entries(schema.properties)) {
      const resolved = this.resolveType(prop);
      const isRequired = requiredSet.has(key);
      const val =
        this.initialValue && this.initialValue[key] !== undefined
          ? this.initialValue[key]
          : prop.default ?? (resolved.inputType === 'checkbox' ? false : '');

      const validators = [];
      if (isRequired && resolved.inputType !== 'checkbox') {
        validators.push(Validators.required);
      }

      controls[key] = [val, validators];
      parsedFields.push({
        key,
        title: prop.title ?? key,
        description: prop.description ?? '',
        inputType: resolved.inputType,
        required: isRequired,
        options: resolved.options,
      });
    }

    this.fields = parsedFields;
    this.form = this.fb.group(controls);
    this.sub = this.form.valueChanges.subscribe(() => this.emitState());
    this.emitState();
  }

  private emitState(): void {
    const raw = this.form.getRawValue();
    const cleaned: Record<string, unknown> = {};
    for (const field of this.fields) {
      const val = raw[field.key];
      if (val === '' || val === null || val === undefined) {
        if (field.required) {
          cleaned[field.key] = val;
        }
        continue;
      }
      if (field.inputType === 'number') {
        const parsed = Number(val);
        if (!Number.isNaN(parsed)) {
          cleaned[field.key] = parsed;
        }
      } else {
        cleaned[field.key] = val;
      }
    }
    this.valueChange.emit(cleaned);
    this.validChange.emit(this.form.valid);
  }

  private resolveType(prop: JsonSchemaProperty): {
    inputType: ParsedField['inputType'];
    options: string[];
  } {
    const candidates = prop.anyOf ? prop.anyOf.filter((c) => c.type !== 'null') : [prop];
    const primary = candidates[0] ?? prop;

    if (primary.enum && primary.enum.length > 0) {
      return { inputType: 'select', options: primary.enum };
    }
    if (prop.format === 'password' || primary.format === 'password') {
      return { inputType: 'password', options: [] };
    }
    if (primary.format === 'date') {
      return { inputType: 'date', options: [] };
    }
    if (primary.type === 'boolean') {
      return { inputType: 'checkbox', options: [] };
    }
    if (primary.type === 'number' || primary.type === 'integer') {
      return { inputType: 'number', options: [] };
    }
    return { inputType: 'text', options: [] };
  }
}
