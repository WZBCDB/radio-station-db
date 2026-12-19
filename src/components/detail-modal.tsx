"use client";

import { useEffect } from "react";
import type { Media, Box } from "@/lib/types";
import BoxDots from "@/components/box-dots";
import GenreTag from "@/components/genre-tag";
import { createClient } from "@/lib/supabase/client";
import { boxToColors } from "@/lib/box-colors";
import { getPhotoUrls, loadNextPhotoUrl, swapJpgJpeg } from "@/lib/photo-url";

const TYPE_LABELS: Record<string, string> = {
  vinyl: "Vinyl Record",
  "45": "45 RPM",
  cd: "CD",
};

interface DetailModalProps {
  item: Media;
  onClose: () => void;
  boxes: Box[];
}

export default function DetailModal({ item, onClose, boxes }: DetailModalProps) {
  useEffect(() => {
    const supabase = createClient();
    supabase.rpc("increment_view_count", { row_id: item.id });
  }, [item.id]);

  const externalPhotoUrls = getPhotoUrls(item.photo_filename);
  const externalPhotoUrl = externalPhotoUrls[0] ?? null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="glass-bright p-7 rounded-xl max-w-2xl w-full max-h-[82vh] overflow-y-auto"
      >
        <div className="flex justify-between items-center mb-5">
          <span className="text-xl font-bold text-white">Item Details</span>
          <button
            onClick={onClose}
            className="text-white/40 hover:text-white text-2xl leading-none"
          >
            &times;
          </button>
        </div>

        <p className="mb-2 text-sm text-white/80">
          <strong>Type:</strong> {TYPE_LABELS[item.media_type] ?? item.media_type}
        </p>
        <p className="mb-2 text-sm text-white/80">
          <strong>Title:</strong> {item.title}
        </p>
        <p className="mb-2 text-sm text-white/80">
          <strong>Artist:</strong> {item.artist}
        </p>
        {item.label && (
          <p className="mb-2 text-sm text-white/80">
            <strong>Label:</strong> {item.label}
          </p>
        )}
        {item.year && (
          <p className="mb-2 text-sm text-white/80">
            <strong>Year:</strong> {item.year}
          </p>
        )}
        {item.condition && (
          <p className="mb-2 text-sm text-white/80">
            <strong>Condition:</strong> {item.condition}
          </p>
        )}
        {item.genres.length > 0 && (
          <div className="mb-2 text-sm text-white/80">
            <strong>Genres:</strong>
            <div className="flex flex-wrap gap-1.5 mt-1">
              {item.genres.map((g) => (
                <GenreTag key={g} name={g} />
              ))}
            </div>
          </div>
        )}
        {item.source_row && (
          <div className="mb-2 text-sm text-white/80 flex items-center gap-2">
            <strong>Record #:</strong>
            <span className="bg-white/20 text-white/70 px-2.5 py-0.5 rounded-full text-xs font-semibold">
              #{item.source_row}
            </span>
          </div>
        )}
        {item.location && (() => {
          const box = boxes.find((b) => b.name === item.location);
          const colors = box ? boxToColors(box).map((c) => ({ name: c.name, hex: c.hex })) : undefined;
          return (
            <div className="bg-white/10 p-3 border-l-4 border-bc-gold rounded my-3 text-sm text-white/80 flex items-center gap-2">
              <strong>Box:</strong> <BoxDots letter={item.location} colors={colors} />
            </div>
          );
        })()}
        {item.notes && (
          <p className="mb-2 text-sm text-white/80">
            <strong>Notes:</strong> {item.notes}
          </p>
        )}

        {(item.photos?.length > 0 || externalPhotoUrl) && (
          <>
            <h3 className="text-base font-bold text-white mt-5 mb-3">
              Photos
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {externalPhotoUrl && (
                <div className="relative rounded-lg overflow-hidden">
                  <img
                    src={externalPhotoUrl}
                    alt={item.title}
                    className="w-full h-36 object-cover"
                    onError={(e) => {
                      const img = e.currentTarget;
                      if (loadNextPhotoUrl(img, externalPhotoUrls)) return;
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
                </div>
              )}
              {item.photos.map((p) => (
                <div key={p.id} className="relative rounded-lg overflow-hidden">
                  <img
                    src={p.url}
                    alt={p.photo_type}
                    className="w-full h-36 object-cover"
                    onError={(e) => {
                      e.currentTarget.style.display = "none";
                    }}
                  />
                  <div className="absolute bottom-0 w-full bg-black/70 text-white text-center text-xs py-1 uppercase font-semibold">
                    {p.photo_type}
                    {p.description ? ` — ${p.description}` : ""}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        <p className="text-white/40 text-xs mt-5 pt-3 border-t border-white/10">
          Added {new Date(item.date_added).toLocaleDateString()}
        </p>
      </div>
    </div>
  );
}
