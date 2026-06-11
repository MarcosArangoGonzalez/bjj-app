package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface ProcessingJobDao extends JpaRepository<ProcessingJob, Long> {

    List<ProcessingJob> findByStatusOrderByCreatedAtAsc(ProcessingJob.Status status, Pageable pageable);
}
