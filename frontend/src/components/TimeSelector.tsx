import type { Period } from '../types';

const PERIODS: { value: Period; label: string }[] = [
  { value: 'week', label: 'Week' },
  { value: 'month', label: 'Month' },
  { value: 'quarter', label: 'Quarter' },
  { value: 'year', label: 'Year' },
];

interface Props {
  value: Period;
  onChange: (p: Period) => void;
}

export default function TimeSelector({ value, onChange }: Props) {
  return (
    <div className="inline-flex rounded-lg bg-gray-100 p-1">
      {PERIODS.map((p) => (
        <button
          key={p.value}
          onClick={() => onChange(p.value)}
          className={`px-4 py-2 rounded-md text-sm font-medium transition-all duration-200 cursor-pointer ${
            value === p.value
              ? 'bg-white text-[#2CA01C] shadow-sm'
              : 'text-gray-500 hover:text-gray-700'
          }`}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}
