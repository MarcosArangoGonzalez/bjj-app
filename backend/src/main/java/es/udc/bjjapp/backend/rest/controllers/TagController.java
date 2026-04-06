package es.udc.bjjapp.backend.rest.controllers;

import es.udc.bjjapp.backend.model.entities.Tag;
import es.udc.bjjapp.backend.model.entities.TagDao;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Sort;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.stream.Collectors;

/**
 * REST controller for the tag vocabulary.
 * The vocabulary is dynamic: it grows as analyses complete and new technique
 * tags are added automatically. To add/remove tags manually, use direct SQL.
 */
@RestController
@RequestMapping("/api/v1/tags")
public class TagController {

    @Autowired
    private TagDao tagDao;

    /**
     * Returns all tag names in the current vocabulary, sorted alphabetically.
     * Useful for autocomplete and populating filter UIs.
     */
    @GetMapping
    public List<String> getAllTags() {
        return tagDao.findAll(Sort.by("name")).stream()
                .map(Tag::getName)
                .collect(Collectors.toList());
    }
}
