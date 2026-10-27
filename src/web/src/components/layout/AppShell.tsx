"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sidebar } from "./Sidebar";
import { Icon } from "@/components/common/Icon";

interface AppShellProps {
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  const pathname = usePathname();

  const nav = [
    { href: "/dashboard", label: "Tổng quan", icon: "grid" },
    { href: "/students", label: "Sinh viên", icon: "users" },
    { href: "/assistant", label: "Trợ lý AI", icon: "spark" },
  ];

  return (
    <div className="app-shell">
      <Sidebar />
      <div className="content">{children}</div>
      <nav className="mobile-nav" aria-label="Điều hướng di động">
        {nav.map((item) => {
          const isActive =
            pathname === item.href ||
            (item.href !== "/dashboard" && pathname.startsWith(item.href));
          return (
            <Link
              key={item.href}
              href={item.href}
              className={isActive ? "active" : ""}
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
};
