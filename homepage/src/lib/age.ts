export const BIRTH_DATE = "2003-09-10";

export function ageFromBirthdate(
  birthDate = BIRTH_DATE,
  now = new Date(),
): number {
  const [year, month, day] = birthDate.split("-").map(Number);
  let age = now.getFullYear() - year;
  const hasHadBirthday =
    now.getMonth() + 1 > month ||
    (now.getMonth() + 1 === month && now.getDate() >= day);
  if (!hasHadBirthday) age -= 1;
  return age;
}
