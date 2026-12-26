import { NgTemplateOutlet } from '@angular/common';
import { Component, input, output } from '@angular/core';

import { Badge } from '../../../ui/badge/badge';
import data from './showcase-questions.json';

interface ShowcaseGroup {
  id: string;
  title: string;
  blurb: string;
  kind: string;
  questions: string[];
}

const GROUPS = data as ShowcaseGroup[];

/** Ready-made questions grouped by who asks them, plus edge cases that show how the app copes. */
@Component({
  selector: 'app-showcase',
  imports: [Badge, NgTemplateOutlet],
  templateUrl: './showcase.html',
})
export class Showcase {
  readonly busy = input(false);
  readonly picked = output<string>();
  protected readonly personas = GROUPS.filter((g) => g.kind === 'persona');
  protected readonly edges = GROUPS.filter((g) => g.kind === 'edge');
}
