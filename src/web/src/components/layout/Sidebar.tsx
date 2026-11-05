"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/common/Icon";
import { useCohort } from "@/context/CohortContext";
import { LogoutButton } from "@/components/auth/LogoutButton";

export const Sidebar: React.FC = () => {
  const pathname = usePathname();
  const { currentCohort } = useCohort();

  const nav = [
    { href: "/dashboard", label: "Tổng quan", icon: "grid" },
    { href: "/students", label: "Sinh viên", icon: "users" },
    { href: "/assistant", label: "Trợ lý AI", icon: "spark", beta: true },
  ];

  return (
    <aside className="sidebar" id="main-sidebar" aria-label="Menu điều hướng chính">
      <div className="brand">
        <Link href="/dashboard" style={{ display: "flex", gap: "12px", alignItems: "center", color: "inherit" }}>
          <div className="brand-mark">
            <Icon name="shield" size={20} />
          </div>
          <div>
            <b>LearnGuard</b>
            <span>Cố vấn học tập</span>
          </div>
        </Link>
      </div>

      <nav>
        {nav.map((item) => {
          const isActive =
            pathname === item.href ||
            (item.href !== "/dashboard" && pathname.startsWith(item.href));
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`nav-item ${isActive ? "active" : ""}`}
              id={`nav-${item.href.replace("/", "")}`}
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
              {item.beta && <span className="beta">THỬ NGHIỆM</span>}
            </Link>
          );
        })}
      </nav>

      <div className="sidebar-bottom">
        <LogoutButton />
        {currentCohort?.is_demo && (
          <div className="demo-label">SYNTHETIC DEMO</div>
        )}
        <div className="advisor">
          <div className="avatar">CV</div>
          <div>
            <b>Cố vấn học tập</b>
            <span>
              {currentCohort?.is_demo
                ? "Dữ liệu thử nghiệm (Demo)"
                : currentCohort
                ? `Học phần: ${currentCohort.cohort_id}`
                : "Môi trường Cố vấn"}
            </span>
          </div>
        </div>
      </div>
    </aside>
  );
};
