package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface TagDao extends JpaRepository<Tag, Long> {

    Optional<Tag> findByName(String name);

}
