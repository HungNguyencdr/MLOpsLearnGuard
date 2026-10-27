import { PredictionDetail } from "@/components/predictions/PredictionDetail";

export default async function StudentDetailPage({ params }: {
  params: Promise<{ enrollmentId: string }>;
}) {
  const { enrollmentId } = await params;
  return <PredictionDetail predictionId={enrollmentId} />;
}
