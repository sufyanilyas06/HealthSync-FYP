import React from 'react';

const ASCII_TO_SUP = {
  '0': '⁰',
  '1': '¹',
  '2': '²',
  '3': '³',
  '4': '⁴',
  '5': '⁵',
  '6': '⁶',
  '7': '⁷',
  '8': '⁸',
  '9': '⁹',
  '+': '⁺',
  '-': '⁻',
};

const SUP_TO_ASCII = Object.fromEntries(
  Object.entries(ASCII_TO_SUP).map(([k, v]) => [v, k])
);

function toSupUnicode(exp) {
  return String(exp)
    .split('')
    .map((ch) => ASCII_TO_SUP[ch] || ch)
    .join('');
}

function fromSupUnicode(sup) {
  return String(sup)
    .split('')
    .map((ch) => SUP_TO_ASCII[ch] || ch)
    .join('');
}

/**
 * Formats any clinical unit string into clean mathematical superscript notation.
 * Examples:
 *   x10^9/l  -> ×10⁹/L
 *   x10^12/l -> ×10¹²/L
 *   10^6/uL  -> 10⁶/µL
 *   mm^3     -> mm³
 */
export function formatScientificUnit(rawUnit) {
  if (!rawUnit) return '';
  let s = String(rawUnit).trim();
  if (!s) return '';

  s = s.replace(/\^\s*([+-]?\d+)/g, (_, exp) => toSupUnicode(exp));
  s = s.replace(/(^|[^A-Za-z])[xX*]\s*10(?=[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻])/g, '$1×10');
  s = s.replace(/\bg\s*\/\s*dl\b/gi, 'g/dL');
  s = s.replace(/\bmg\s*\/\s*dl\b/gi, 'mg/dL');
  s = s.replace(/\bmg\s*\/\s*l\b/gi, 'mg/L');
  s = s.replace(/\bmmol\s*\/\s*l\b/gi, 'mmol/L');
  s = s.replace(/\bmeq\s*\/\s*l\b/gi, 'mEq/L');
  s = s.replace(/\buiu\s*\/\s*ml\b/gi, 'µIU/mL');
  s = s.replace(/\bmiu\s*\/\s*l\b/gi, 'mIU/L');
  s = s.replace(/\bng\s*\/\s*ml\b/gi, 'ng/mL');
  s = s.replace(/\bpg\s*\/\s*ml\b/gi, 'pg/mL');
  s = s.replace(/\biu\s*\/\s*l\b/gi, 'IU/L');
  s = s.replace(/(^|[^A-Za-z])u\s*\/\s*l\b/gi, '$1U/L');
  s = s.replace(/\/\s*ul\b/gi, '/µL');
  s = s.replace(/\bfl\b/gi, 'fL');
  s = s.replace(/\/\s*l\b/g, '/L');
  return s;
}

/**
 * React component that renders scientific powers using true HTML <sup> tags
 * (e.g. `×10<sup>9</sup>/L`, `×10<sup>12</sup>/L`, `10<sup>6</sup>/µL`, `mm<sup>3</sup>`)
 * so exponents look crisp and uniform across every browser & OS.
 */
export function ScientificText({ text }) {
  if (text == null || text === '') return null;
  const formatted = formatScientificUnit(String(text));
  const parts = [];
  const regex = /(\^\s*([+-]?\d+)|([⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+))/g;
  let lastIndex = 0;
  let match;
  let key = 0;

  while ((match = regex.exec(formatted)) !== null) {
    if (match.index > lastIndex) {
      parts.push(<React.Fragment key={key++}>{formatted.slice(lastIndex, match.index)}</React.Fragment>);
    }
    const exp = match[2] || fromSupUnicode(match[3] || '');
    parts.push(
      <sup
        key={key++}
        style={{
          fontSize: '0.68em',
          lineHeight: 0,
          position: 'relative',
          verticalAlign: 'baseline',
          top: '-0.42em',
          fontWeight: 700,
        }}
      >
        {exp}
      </sup>
    );
    lastIndex = regex.lastIndex;
  }

  if (lastIndex < formatted.length) {
    parts.push(<React.Fragment key={key++}>{formatted.slice(lastIndex)}</React.Fragment>);
  }

  return <>{parts}</>;
}
