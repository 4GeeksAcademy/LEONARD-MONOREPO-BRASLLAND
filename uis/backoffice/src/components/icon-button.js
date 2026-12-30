export function iconButton(icon, label, className = 'button secondary icon-button') {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = className;
  button.title = label;
  button.setAttribute('aria-label', label);
  const image = document.createElement('i');
  image.dataset.lucide = icon;
  image.setAttribute('aria-hidden', 'true');
  button.append(image);
  return button;
}
