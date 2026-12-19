-- Allow descriptive custom box labels such as "W, X, Y, Z1".
alter table public.media drop constraint if exists media_location_box_letter;
alter table public.media drop constraint if exists media_location_check;
alter table public.media add constraint media_location_check
  check (location is null or length(location) between 1 and 100);