"use client";

import type { Media, Box } from "@/lib/types";
import BoxDots from "@/components/box-dots";
import GenreTag from "@/components/genre-tag";
import { boxToColors } from "@/lib/box-colors";
import { getPhotoUrls, loadNextPhotoUrl, swapJpgJpeg } from "@/lib/photo-url";

const TYPE_LABELS: Record<string, string> = {
  vinyl: "Vinyl",
  "45": "45 RPM",
  cd: "CD",
};

interface MediaCardProps {
  item: Media;
  isAdmin: boolean;
  onView: (item: Media) => void;
  onEdit: (item: Media) => void;
  onDelete: (id: string) => void;
  boxes: Box[];
}

export default function MediaCard({
  item,
  isAdmin,
  onView,
  onEdit,
  onDelete,
  boxes,
}: MediaCardProps) {
  const cover = item.photos?.find((p) => p.photo_type === "cover") ?? item.photos?.[0];
  const photoUrls = getPhotoUrls(item.photo_filename);
  const photoUrl = photoUrls[0] ?? cover?.url;

  return (
    <div
      onClick={() => onView(item)}
      className="glass rounded-xl overflow-hidden hover:-translate-y-1 hover:shadow-xl transition cursor-pointer"
    >
      {photoUrl ? (
        <img
          src={photoUrl}
          alt={item.title}
          className="w-full h-56 object-cover"
          onError={(e) => {
            const img = e.currentTarget;
            if (loadNextPhotoUrl(img, photoUrls)) return;
            if (img.dataset.extensionFallbackTried) {
              img.style.display = "none";
              return;
            }
            const alt = swapJpgJpeg(img.src);
            if (alt) {
              img.dataset.extensionFallbackTried = "1";
              img.src = alt;
            } else {
              img.style.display = "none";
            }
          }}
        />
      ) : (
        <div className="w-full h-56 bg-gradient-to-br from-bc-maroon to-bc-maroon-dark flex items-center justify-center text-5xl">
          🎵
        </div>
      )}
      <div className="p-4">
        <span className="inline-block bg-bc-gold text-white px-3 py-0.5 rounded-full text-xs font-bold uppercase tracking-wide mb-2">
          {TYPE_LABELS[item.media_type] ?? item.media_type}
        </span>
        <div className="font-bold text-white leading-tight mb-1">
          {item.title}
        </div>
        <div className="text-white/70 text-sm mb-1">{item.artist}</div>
        {item.location && (() => {
          const box = boxes.find((b) => b.name === item.location);
          const colors = box ? boxToColors(box).map((c) => ({ name: c.name, hex: c.hex })) : undefined;
          return (
            <div className="mb-1">
              <BoxDots letter={item.location} size="sm" colors={colors} />
            </div>
          );
        })()}
        {item.label && (
          <div className="text-white/50 text-xs mb-2">{item.label}</div>
        )}
        {item.genres.length > 0 && (
          <div className="flex flex-wrap gap-1 mb-3">
            {item.genres.map((g) => (
              <GenreTag key={g} name={g} />
            ))}
          </div>
        )}
        {item.source_row && (
          <div className="mb-3">
            <span className="bg-white/20 text-white/70 px-2 py-0.5 rounded-full text-xs font-semibold">
              Record #{item.source_row}
            </span>
          </div>
        )}
        {isAdmin && (
          <div className="flex gap-2">
            <button
              onClick={(e) => {
                e.stopPropagation();
                onEdit(item);
              }}
              className="flex-1 py-2 text-xs bg-bc-maroon text-white rounded font-semibold hover:bg-bc-maroon-dark transition"
            >
              Edit
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation();
                onDelete(item.id);
              }}
              className="flex-1 py-2 text-xs bg-red-500 text-white rounded font-semibold hover:bg-red-600 transition"
            >
              Delete
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
