export type NavItem = {
  label: string;
  path: string;
  icon: string;
};

export type Status =
  | "Healthy"
  | "Attention"
  | "Blocked"
  | "Active"
  | "Pending"
  | "Executed"
  | "Rejected";

export type Client = {
  id: string;
  name: string;
  initials: string;
  profile: string;
  capital: string;
  status: Status;
};

export type Activity = {
  title: string;
  description: string;
  time: string;
  tone: "green" | "blue" | "amber" | "red";
};