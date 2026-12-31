"use client";

import { useState } from "react";

import { GoalsPanel, type ReachLevelRequest } from "@/components/learn/items/GoalsPanel";
import { PanelFold } from "@/components/learn/items/PanelFold";
import { ProgressCard } from "@/components/learn/items/ProgressCard";
import { WonderJar } from "@/components/learn/items/WonderJar";
import { SessionPanels } from "@/components/learn/SessionPanels";
import type { KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import type { KcItemsPayload } from "@/lib/kc-items";
import {
  chatProgressSummary,
  keySuccessSummary,
  sessionBlockType,
  tutorSummary,
  wonderJarSummary,
} from "@/lib/panel-summaries";
import type { TutorConfigSlice } from "@/lib/session-levers";
import type { Student } from "@/lib/types";

export function GoalsSessionRail({
  items,
  session,
  progress,
  course,
  learner,
  tutorConfig,
  selectedGoalId,
  onSelectGoal,
  onSaved,
  onReachLevel,
  onFinish,
  finishDisabled = false,
}: {
  items: KcItemsPayload;
  session: KcTutorSession;
  progress: KcProgress | null;
  course: KcTutorCourse | null;
  learner: Student | null;
  tutorConfig?: TutorConfigSlice | null;
  selectedGoalId?: string | null;
  onSelectGoal?: (goalId: string) => void;
  onSaved: () => void;
  onReachLevel?: (request: ReachLevelRequest) => void;
  onFinish?: () => void;
  finishDisabled?: boolean;
}) {
  const blockType = sessionBlockType(session);
  const [tutorLine, setTutorLine] = useState(() =>
    tutorSummary({
      overlay: session.session_overlay,
      learner,
      tutorConfig,
      blockType,
    }),
  );

  return (
    <div className="il-fold-stack">
      <PanelFold title="Topic Goals" summary={keySuccessSummary(items)} defaultOpen>
        <GoalsPanel
          items={items}
          selectedGoalId={selectedGoalId}
          onSelectGoal={onSelectGoal}
          onReachLevel={onReachLevel}
          onFinish={onFinish}
          finishDisabled={finishDisabled}
          videoLinks={session.video_links}
          embedded
        />
      </PanelFold>
      <PanelFold title="Tutor" summary={tutorLine}>
        <SessionPanels
          progress={progress}
          course={course}
          session={session}
          learner={learner}
          tutorConfig={tutorConfig}
          onSaved={onSaved}
          onSummary={setTutorLine}
          settingsOnly
          embedded
        />
      </PanelFold>
      <PanelFold title="My Wonder Jar" summary={wonderJarSummary(items)}>
        <WonderJar items={items} embedded />
      </PanelFold>
      <PanelFold title="How this chat is going" summary={chatProgressSummary(items)}>
        <ProgressCard items={items} embedded />
      </PanelFold>
    </div>
  );
}
