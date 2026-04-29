import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, Image, FileCode } from "lucide-react";

interface DropZoneProps {
  onDrop: (files: File[]) => void;
  accept?: Record<string, string[]>;
  label: string;
  icon?: "image" | "code" | "file";
  multiple?: boolean;
}

export default function DropZone({
  onDrop,
  accept,
  label,
  icon = "file",
  multiple = true,
}: DropZoneProps) {
  const onDropAccepted = useCallback(
    (acceptedFiles: File[]) => {
      onDrop(acceptedFiles);
    },
    [onDrop]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDropAccepted,
    accept,
    multiple,
  });

  const IconComponent = icon === "image" ? Image : icon === "code" ? FileCode : Upload;

  return (
    <div
      {...getRootProps()}
      className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
        isDragActive
          ? "border-blue-500 bg-blue-500/10"
          : "border-surface-600 hover:border-gray-500 hover:bg-surface-700/50"
      }`}
    >
      <input {...getInputProps()} />
      <IconComponent size={40} className="mx-auto mb-3 text-gray-500" />
      <p className="text-sm text-gray-400">
        {isDragActive ? "Drop files here..." : label}
      </p>
      <p className="text-xs text-gray-600 mt-1">
        {multiple ? "Drag & drop or click to select files" : "Drag & drop or click to select a file"}
      </p>
    </div>
  );
}
