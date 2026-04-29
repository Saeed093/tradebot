import { useQuery } from "@tanstack/react-query";
import { getDatasetStats } from "../../api/client";
import { Image, FileCode, TrendingUp } from "lucide-react";

export default function DatasetStats() {
  const { data, isLoading } = useQuery({
    queryKey: ["datasetStats"],
    queryFn: () => getDatasetStats().then((r) => r.data),
  });

  if (isLoading) {
    return <div className="card animate-pulse h-24" />;
  }

  const stats = [
    {
      label: "Total Charts",
      value: data?.total_charts ?? 0,
      icon: Image,
      color: "text-blue-400",
    },
    {
      label: "Annotated",
      value: data?.annotated_charts ?? 0,
      icon: TrendingUp,
      color: "text-green-400",
    },
    {
      label: "Scripts",
      value: data?.total_scripts ?? 0,
      icon: FileCode,
      color: "text-purple-400",
    },
  ];

  return (
    <div className="grid grid-cols-3 gap-4">
      {stats.map((stat) => (
        <div key={stat.label} className="card flex items-center gap-3">
          <stat.icon size={24} className={stat.color} />
          <div>
            <p className="text-2xl font-bold">{stat.value}</p>
            <p className="text-xs text-gray-500">{stat.label}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
