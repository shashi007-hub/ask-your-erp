import {
  Component,
  ElementRef,
  HostListener,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { LucideArrowUp, LucideLoaderCircle } from '@lucide/angular';

import { Kbd } from '../../../ui/kbd/kbd';

const EXAMPLES = [
  'How many customers do we have?',
  'Top 5 products by revenue',
  'Which vendors have open purchase orders?',
  'Total invoiced amount per month this year',
];

@Component({
  selector: 'app-question-composer',
  imports: [FormsModule, Kbd, LucideArrowUp, LucideLoaderCircle],
  templateUrl: './question-composer.html',
})
export class QuestionComposer {
  readonly busy = input(false);
  readonly submitted = output<string>();
  protected readonly text = signal('');
  protected readonly examples = EXAMPLES;
  private readonly box = viewChild.required<ElementRef<HTMLTextAreaElement>>('box');

  @HostListener('document:keydown', ['$event'])
  protected onShortcut(event: KeyboardEvent): void {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      this.box().nativeElement.focus();
    }
  }

  protected onEnter(event: Event): void {
    const key = event as KeyboardEvent;
    if (key.shiftKey) return; // Shift+Enter: new line
    event.preventDefault();
    this.submit();
  }

  protected useExample(example: string): void {
    this.text.set(example);
    this.submit();
  }

  protected submit(): void {
    const question = this.text().trim();
    if (question.length < 3 || this.busy()) return;
    this.submitted.emit(question);
  }
}
