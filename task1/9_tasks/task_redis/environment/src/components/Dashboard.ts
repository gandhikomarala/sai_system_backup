import { renderHeader } from './Header';
import { renderFooter } from './Footer';

export function renderDashboard(): string {
  const header = renderHeader();
  const footer = renderFooter();
  return `
    <main class="dashboard">
      ${header}
      <section><h2>Dashboard Content</h2><p>Server status: Active</p></section>
      ${footer}
    </main>
  `;
}
