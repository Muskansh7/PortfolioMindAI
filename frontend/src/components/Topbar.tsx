import { Bell, ChevronDown, Search } from "lucide-react";

type Props = {
  title: string;
  section: string;
};

export default function Topbar({
  section
}: Props) {
  return (
    <header className="topbar">
      <div className="breadcrumbs">
        <span>Workspace</span>
        <span className="crumb-slash">/</span>
        <strong>{section}</strong>
      </div>

      <div className="topbar-right">
        <div className="search-box">
          <Search size={16} />
          <input
            placeholder="Search clients, assets..."
            aria-label="Search"
          />
        </div>

        <button
          className="icon-button"
          aria-label="Notifications"
        >
          <Bell size={18} />
          <i />
        </button>

        <div className="profile-chip">
          <div className="profile-avatar">AD</div>
          <span>Administrator</span>
          <ChevronDown size={14} />
        </div>
      </div>
    </header>
  );
}